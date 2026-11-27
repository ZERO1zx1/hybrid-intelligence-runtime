"""Operational receipts and scope-limited documentation retrieval."""
import hashlib
import os
import tempfile
import re
import sqlite3
import time
from contextlib import closing
from pathlib import Path

from verified import ROOT, STATE

DB = STATE / "operations.sqlite3"
DOCS = ("README.md", "V10.2.md", "training/V11.md", "KNOWN_LIMITATIONS.md")
TERMS = re.compile(r"[\w-]{2,40}", re.UNICODE)

def connect():
    STATE.mkdir(parents=True,exist_ok=True,mode=0o700)
    db = sqlite3.connect(DB, timeout=5)
    try:
        db.execute("PRAGMA foreign_keys=ON")
        for attempt in range(6):
            try:
                mode=db.execute("PRAGMA journal_mode").fetchone()[0]
                if mode!="wal":
                    db.execute("PRAGMA journal_mode=WAL")
                break
            except sqlite3.OperationalError as exc:
                if "locked" not in str(exc) or attempt==5:
                    raise
                time.sleep(.02*(attempt+1))
        current=db.execute("PRAGMA user_version").fetchone()[0]
        if current in (0,1):
            db.execute("BEGIN IMMEDIATE")
            current=db.execute("PRAGMA user_version").fetchone()[0]
        if current==0:
            for sql in (
                "CREATE TABLE task (receipt INTEGER PRIMARY KEY, task_id TEXT NOT NULL, op TEXT NOT NULL, at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)",
                "CREATE TABLE outcome (receipt INTEGER PRIMARY KEY REFERENCES task(receipt) ON DELETE CASCADE, route TEXT NOT NULL, status TEXT NOT NULL, evidence TEXT, elapsed_ms REAL NOT NULL)",
                "CREATE INDEX task_time ON task(at)",
                "CREATE INDEX outcome_status ON outcome(status)",
                "PRAGMA user_version=1",
            ):
                db.execute(sql)
            current=1
        if current==1:
            db.execute("CREATE TABLE receipt_clock (singleton INTEGER PRIMARY KEY CHECK(singleton=1), value INTEGER NOT NULL)")
            db.execute("INSERT INTO receipt_clock SELECT 1,COALESCE(MAX(receipt),0) FROM task")
            db.execute("CREATE INDEX IF NOT EXISTS task_id_receipt ON task(task_id,receipt)")
            db.execute("PRAGMA user_version=2")
        elif current!=2:
            raise RuntimeError(f"unsupported state schema version {current}")
        db.commit()
    except BaseException:
        db.close()
        raise
    DB.chmod(0o600)
    return db

def record(task_id, op, reply, elapsed):
    with closing(connect()) as db, db:
        cur=db.execute("UPDATE receipt_clock SET value=value+1 WHERE singleton=1 RETURNING value")
        receipt=cur.fetchone()[0]
        db.execute("INSERT INTO task(receipt,task_id,op) VALUES(?,?,?)",(receipt,task_id,op))
        db.execute("INSERT INTO outcome VALUES(?,?,?,?,?)",
                   (receipt,reply.route,reply.status,reply.evidence,elapsed))

def counts():
    with closing(connect()) as db:
        return dict(db.execute("SELECT status, count(*) FROM outcome GROUP BY status"))

def history(task_id):
    with closing(connect()) as db:
        rows=db.execute("""SELECT task.task_id, task.op, task.at, route, status, evidence, elapsed_ms
                        FROM task JOIN outcome USING(receipt) WHERE task.task_id=?
                        ORDER BY receipt DESC LIMIT 20""",(task_id,)).fetchall()
    return [dict(zip(("id","op","at","route","status","evidence","elapsed_ms"), row)) for row in rows]

def search(query, limit=5):
    # Construct literal FTS terms, never pass caller-provided query syntax.
    terms=sorted(set(TERMS.findall(query)))[:12]
    if not terms:
        return []
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("CREATE VIRTUAL TABLE docs USING fts5(source UNINDEXED,line UNINDEXED,digest UNINDEXED,body)")
        for name in DOCS:
            path=ROOT/name
            if not path.is_file() or not path.resolve().is_relative_to(ROOT):
                continue
            raw=path.read_bytes()
            sha=hashlib.sha256(raw).hexdigest()
            db.executemany("INSERT INTO docs VALUES(?,?,?,?)",
                           ((name,i,sha,s) for i,s in enumerate(raw.decode().splitlines(),1) if s.strip()))
        found=db.execute("SELECT source,line,digest,body FROM docs WHERE docs MATCH ? ORDER BY rank,rowid LIMIT ?",
                         (" OR ".join('"'+t+'"' for t in terms),limit)).fetchall()
    return [dict(source=n,line=i,sha256=h,text=t[:700]) for n,i,h,t in found]

def _publish_snapshot(src, destination):
    if destination.exists():
        raise FileExistsError(destination)
    with tempfile.TemporaryDirectory(dir=destination.parent) as folder:
        candidate=Path(folder)/"snapshot.sqlite3"
        with closing(sqlite3.connect(candidate)) as dst:
            src.backup(dst)
        verify_snapshot(candidate)
        candidate.chmod(0o600)
        os.link(candidate,destination)

def backup(destination):
    with closing(connect()) as src:
        _publish_snapshot(src,destination)

def verify_snapshot(path):
    """Validate a read-only receipt snapshot before any import."""
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro", uri=True)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        if db.execute("PRAGMA integrity_check").fetchall()!=[("ok",)]:
            raise ValueError("snapshot integrity check failed")
        version=db.execute("PRAGMA user_version").fetchone()[0]
        if version not in (1,2):
            raise ValueError("unsupported snapshot schema")
        schema=dict(db.execute("SELECT name,sql FROM sqlite_schema WHERE type='table'"))
        expected={"task","outcome"} | ({"receipt_clock"} if version==2 else set())
        extra=db.execute("SELECT 1 FROM sqlite_schema WHERE type IN ('trigger','view')").fetchone()
        columns={
            "task":("receipt","task_id","op","at"),
            "outcome":("receipt","route","status","evidence","elapsed_ms"),
            "receipt_clock":("singleton","value"),
        }
        exact_columns=all(tuple(row[1] for row in db.execute(f"PRAGMA table_info({name})"))==columns[name]
                          for name in expected)
        if set(schema)!=expected or not exact_columns or extra or db.execute("PRAGMA foreign_key_check").fetchall():
            raise ValueError("unexpected snapshot schema or foreign key violations")

def restore(source, destination):
    """Restore into a new path; never replace a live database."""
    verify_snapshot(source)
    with closing(sqlite3.connect(source.resolve().as_uri()+"?mode=ro", uri=True)) as src:
        src.execute("PRAGMA trusted_schema=OFF")
        _publish_snapshot(src,destination)

def export_receipts(after=0, limit=100):
    if after<0 or not 1<=limit<=1000:
        raise ValueError("invalid cursor or page size")
    with closing(connect()) as db:
        db.row_factory=sqlite3.Row
        return [dict(r) for r in db.execute("""SELECT receipt,task_id,op,at,route,status,evidence,elapsed_ms
            FROM task JOIN outcome USING(receipt) WHERE receipt>? ORDER BY receipt LIMIT ?""",(after,limit))]

def retention(before, *, apply=False):
    """Count or remove old receipts. Callers must explicitly select apply."""
    import datetime
    cutoff=datetime.date.fromisoformat(before).isoformat()
    with closing(connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        count=db.execute("SELECT count(*) FROM task WHERE at<?",(cutoff,)).fetchone()[0]
        if apply:
            db.execute("DELETE FROM task WHERE at<?",(cutoff,))
    return count
