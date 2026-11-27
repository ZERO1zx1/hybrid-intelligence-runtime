"""Persist a verified base-model selection for the next gateway start."""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import stat

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATABASE = ROOT / ".v102-state/model-selection.sqlite3"


def verify_base(path, manifest):
    path = path.resolve(strict=True)
    entry = next((item for item in manifest["models"] if item["file"] == path.name), None)
    if entry is None:
        raise ValueError("only pinned base models can be selected")
    if not stat.S_ISREG(path.stat().st_mode):
        raise ValueError("base model must be a regular file")
    with path.open("rb") as artifact:
        if path.stat().st_size != entry["bytes"] or hashlib.file_digest(artifact, "sha256").hexdigest() != entry["sha256"]:
            raise ValueError("base model integrity check failed")
    return str(path)


def open_database(path):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    path.touch(mode=0o600, exist_ok=True)
    return sqlite3.connect(path, timeout=2)


def selection(path, action, selected=None):
    if not path.is_file() and action == "status":
        return {"selected": None, "previous": None}
    with closing(open_database(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS selections(
                   singleton INTEGER PRIMARY KEY CHECK(singleton=1), selected TEXT, previous TEXT)""")
        current, previous = db.execute("SELECT selected,previous FROM selections WHERE singleton=1").fetchone() or (None, None)
        if action == "activate" and selected != current:
            current, previous = selected, current
        elif action == "rollback":
            if previous is None:
                raise ValueError("no previous selection is available")
            current, previous = previous, current
        if action != "status":
            db.execute("""INSERT INTO selections VALUES(1,?,?) ON CONFLICT(singleton) DO UPDATE
                       SET selected=excluded.selected,previous=excluded.previous""", (current, previous))
        return {"selected": current, "previous": previous}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=Path(os.environ.get("HIR_MODEL_DATABASE", DEFAULT_DATABASE)))
    subcommands = parser.add_subparsers(dest="action", required=True)
    subcommands.add_parser("status")
    subcommands.add_parser("path")
    subcommands.add_parser("rollback")
    subcommands.add_parser("activate").add_argument("model", type=Path)
    args = parser.parse_args()
    try:
        manifest = json.loads((ROOT / "models.json").read_text())
        verified = verify_base(args.model, manifest) if args.action == "activate" else None
        action = "status" if args.action == "path" else args.action
        result = selection(args.database, action, verified)
        if args.action == "path":
            if not result["selected"]:
                raise ValueError("no base model selected")
            selected = Path(result["selected"]).resolve(strict=True)
            if selected.name not in {item["file"] for item in manifest["models"]}:
                raise ValueError("stored selection is no longer a pinned base model")
            print(selected)
        else:
            print(json.dumps(result))
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
