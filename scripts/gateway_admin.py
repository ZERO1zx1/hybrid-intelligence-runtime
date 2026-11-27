"""Inspect, export, and snapshot the local gateway journal."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3

SCHEMA = {
    "gateway_task": ("task_id", "status", "updated_at"),
    "gateway_event": ("sequence", "task_id", "status", "at"),
    "sqlite_sequence": ("name", "seq"),
}


def open_readonly(path):
    return sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=0.5)


def verify(db):
    db.execute("PRAGMA trusted_schema=OFF")
    if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise ValueError("journal integrity check failed")
    version = db.execute("PRAGMA user_version").fetchone()[0]
    tables = dict(db.execute("SELECT name,type FROM sqlite_schema WHERE type IN ('table','trigger','view')"))
    if version != 1 or tables != dict.fromkeys(SCHEMA, "table"):
        raise ValueError("unexpected gateway journal schema")
    for name, columns in SCHEMA.items():
        if tuple(row[1] for row in db.execute(f"PRAGMA table_info({name})")) != columns:
            raise ValueError(f"unexpected journal columns for {name}")


def snapshot(source, destination):
    import os
    import tempfile

    if destination.exists():
        raise FileExistsError(destination)
    with closing(open_readonly(source)) as src, tempfile.TemporaryDirectory(dir=destination.parent) as directory:
        verify(src)
        candidate = Path(directory) / "gateway.sqlite3"
        with closing(sqlite3.connect(candidate)) as dst:
            src.backup(dst)
            verify(dst)
        candidate.chmod(0o600)
        with candidate.open("rb") as handle:
            os.fsync(handle.fileno())
        os.link(candidate, destination)


def export_events(db, after, limit):
    if after < 0 or not 1 <= limit <= 1000:
        raise ValueError("invalid cursor or page size")
    db.row_factory = sqlite3.Row
    return [dict(row) for row in db.execute(
        "SELECT sequence,task_id,status,at FROM gateway_event WHERE sequence>? ORDER BY sequence LIMIT ?",
        (after, limit),
    )]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--journal", type=Path, default=Path(".v102-state/gateway.sqlite3"))
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("verify")
    commands.add_parser("backup").add_argument("destination", type=Path)
    restore = commands.add_parser("restore")
    restore.add_argument("source", type=Path)
    restore.add_argument("destination", type=Path)
    export = commands.add_parser("export")
    export.add_argument("--after", type=int, default=0)
    export.add_argument("--limit", type=int, default=100)
    args = parser.parse_args()
    if args.command == "backup":
        snapshot(args.journal, args.destination)
    elif args.command == "restore":
        snapshot(args.source, args.destination)
    else:
        with closing(open_readonly(args.journal)) as db:
            verify(db)
            if args.command == "export":
                print(json.dumps(export_events(db, args.after, args.limit)))
            else:
                print(json.dumps({"integrity": "ok", "schema": 1}))


if __name__ == "__main__":
    main()
