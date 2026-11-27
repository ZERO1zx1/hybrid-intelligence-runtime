"""Release regressions for operational state and the document boundary."""
import concurrent.futures
import sqlite3

import pytest

import operations
from verified import Reply

def test_transactional_concurrent_record_and_backup(tmp_path,monkeypatch):
    monkeypatch.setattr(operations,"STATE",tmp_path)
    monkeypatch.setattr(operations,"DB",tmp_path/"operations.sqlite3")
    reply=Reply(id="fixture",route="python",status="verified",result=4)
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda _:operations.record("fixture","sum",reply,.1),range(12)))
    assert operations.counts()=={"verified":12}
    assert len(operations.history("fixture"))==12
    copy=tmp_path/"backup.sqlite3"
    operations.backup(copy)
    with sqlite3.connect(copy) as db:
        assert db.execute("PRAGMA integrity_check").fetchone()==("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall()==[]
        assert db.execute("SELECT count(*) FROM outcome").fetchone()==(12,)
    with pytest.raises(FileExistsError):
        operations.backup(copy)

def test_retrieval_boundary_and_citation(tmp_path,monkeypatch):
    external=tmp_path/"external"
    external.write_text("unknown private fixture")
    project=tmp_path/"project"
    project.mkdir()
    (project/"allowed.md").write_text("first\nrollback evidence\n")
    (project/"unsafe.md").symlink_to(external)
    monkeypatch.setattr(operations,"ROOT",project)
    monkeypatch.setattr(operations,"DOCS",("allowed.md","unsafe.md"))
    hits=operations.search('rollback" OR unknown:*')
    assert [r["source"] for r in hits]==["allowed.md"]
    assert hits[0]["line"]==2

def test_lifecycle_round_trip(tmp_path,monkeypatch):
    monkeypatch.setattr(operations,"STATE",tmp_path)
    monkeypatch.setattr(operations,"DB",tmp_path/"operations.sqlite3")
    reply=Reply(id="fixture",route="python",status="verified",result=4)
    for _ in range(3):
        operations.record("test","sum",reply,.1)
    first=operations.export_receipts(limit=2)
    assert len(first)==2 and len(operations.export_receipts(after=first[-1]["receipt"]))==1
    backup=tmp_path/"backup"
    restored=tmp_path/"restored"
    operations.backup(backup)
    operations.restore(backup,restored)
    with pytest.raises(FileExistsError):
        operations.restore(backup,restored)
    assert operations.retention("2999-01-01")==3 and operations.counts()=={"verified":3}
    assert operations.retention("2999-01-01",apply=True)==3 and operations.counts()=={}
    operations.record("new","sum",reply,.1)
    assert operations.export_receipts(after=3)[0]["receipt"]==4
    monkeypatch.setattr(operations,"DB",restored)
    assert operations.counts()=={"verified":3}
    damaged=tmp_path/"bad"
    damaged.write_bytes(b"not a database")
    with pytest.raises(sqlite3.DatabaseError):
        operations.restore(damaged,tmp_path/"never-created")
    assert not (tmp_path/"never-created").exists()

def test_schema_v1_migration(tmp_path,monkeypatch):
    monkeypatch.setattr(operations,"STATE",tmp_path)
    monkeypatch.setattr(operations,"DB",tmp_path/"operations.sqlite3")
    reply=Reply(id="fixture",route="python",status="verified",result=4)
    operations.record("prior","sum",reply,.1)
    with sqlite3.connect(operations.DB) as db:
        db.execute("DROP TABLE receipt_clock")
        db.execute("PRAGMA user_version=1")
    operations.record("new","sum",reply,.1)
    assert [r["receipt"] for r in operations.export_receipts()]==[1,2]
    with sqlite3.connect(operations.DB) as db:
        assert db.execute("PRAGMA user_version").fetchone()==(2,)

def test_aborted_write_recovers(tmp_path,monkeypatch):
    import subprocess
    import sys
    monkeypatch.setattr(operations,"STATE",tmp_path)
    monkeypatch.setattr(operations,"DB",tmp_path/"operations.sqlite3")
    assert operations.counts()=={}
    process=subprocess.run([sys.executable,"-c",
        "import os,sqlite3,sys; c=sqlite3.connect(sys.argv[1]); "
        "c.execute('BEGIN IMMEDIATE'); c.execute('INSERT INTO task(task_id,op) VALUES (?,?)',"
        "('uncommitted','sum')); os._exit(23)",str(operations.DB)],check=False,timeout=5)
    assert process.returncode==23
    assert operations.export_receipts()==[]
    operations.record("recovered","sum",Reply(id="x",route="python",status="verified",result=4),.1)
    assert operations.counts()=={"verified":1}
