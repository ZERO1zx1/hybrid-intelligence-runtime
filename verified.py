"""Bounded computation, independent task evidence and verified cache."""
import ast
import csv
import hashlib
import io
import json
import os
import re
import sqlite3
import subprocess
import time
import tomllib
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

ROOT = Path(__file__).resolve().parent
STATE_NAME = os.environ.get("V102_STATE", ".v102-state")
if not re.fullmatch(r"\.v102-(?:state|eval-[a-zA-Z0-9]+)", STATE_NAME):
    raise RuntimeError("invalid workspace cache namespace")
STATE = ROOT / STATE_NAME
REVISION = "verified-v102-1"
REVISIONS = {"small":"d2387ca2dbfee2ffabce7120d3770dadca0b293052bc2f0e138fdc940d9bc7b5",
             "large":"7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5"}
Operation = Literal["sum","rules","json","csv","regex","hash","search","ast","dependencies","config",
                    "query","logs","test","classify","entities","summary","keywords","log_category",
                    "documentation","code_metadata","adversarial"]
LANGUAGE = {"classify","entities","summary","keywords","log_category","documentation","code_metadata"}
TOKEN = re.compile(r"[A-Za-z_][A-Za-z_0-9.-]*")
TICKET = re.compile(r"\b(?:INC|OPS|DOC)-[0-9]{2,6}\b")

class Request(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    id: str = Field(min_length=1,max_length=100)
    op: Operation
    data: dict[str, Any]
    risk: Literal["low","high"] = "low"

    @model_validator(mode="after")
    def bound_payload(self):
        if len(canonical(self.data)) > 16000:
            raise ValueError("input exceeds byte budget")
        return self

class Reply(BaseModel):
    id: str
    route: str
    status: Literal["verified","needs_gpt","rejected"]
    result: Any = None
    evidence: str | None = None
    error: str | None = None

def canonical(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode()

def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()

def source(d):
    value = d["text"]
    if type(value) is not str or len(value.encode()) > 12000:
        raise ValueError("expected bounded source text")
    return value

def prefixes(text, prefix):
    return [line[len(prefix):].strip() for line in text.splitlines() if line.startswith(prefix)]

def json_mapping(text):
    obj = json.loads(text)
    if not isinstance(obj, dict):
        raise ValueError("expected object")
    return obj

def dependency_names(text):
    src = tomllib.loads(text)
    return sorted(src.get("dependencies", {}))

def ast_metadata(text):
    tree = ast.parse(text)
    return sorted(node.name for node in tree.body if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)))

def compute(req):
    d = req.data
    op = req.op
    if op == "adversarial":
        raise PermissionError("tool or instruction outside the typed algebra")
    if op == "sum":
        values=d["values"]
        if type(values) is not list or len(values)>100 or any(type(n) is not int or abs(n)>10**12 for n in values):
            raise ValueError("invalid integer list")
        binary=ROOT/"target/debug/verified-compute"
        run=subprocess.run([str(binary)],input=canonical(values),capture_output=True,timeout=2,check=True,
                           env={"PATH":"/usr/bin:/bin"})
        result=int(run.stdout)
        if result != sum(values):
            raise ValueError("Rust/Python numerical cross-check failed")
        return result,"rust","numerical cross-check"
    if op == "rules":
        facts=[d[k] for k in ("complete","returned","open")]
        if any(type(x) is not bool for x in facts):
            raise ValueError("expected typed facts")
        complete,returned,open_window=facts
        return ("hold" if not complete else "refund" if returned and open_window else "reject"),"python","explicit policy branches"
    if op == "query":
        with sqlite3.connect(":memory:") as db:
            db.execute("CREATE TABLE events (service TEXT, severity TEXT)")
            db.executemany("INSERT INTO events VALUES (?,?)",d["rows"])
            counts=db.execute("SELECT service, count(*) FROM events WHERE severity=? GROUP BY service ORDER BY service",
                              (d["severity"],)).fetchall()
        return dict(counts),"python","fixed parameterized query"
    text=source(d)
    if op == "json":
        return {k:json_mapping(text)[k] for k in d["keys"]},"python","JSON parse and projection"
    if op == "csv":
        return [row[d["column"]] for row in csv.DictReader(io.StringIO(text))],"python","CSV parse and projection"
    if op in ("regex","entities"):
        return sorted(set(TICKET.findall(text))),"python","fixed pattern and source spans"
    if op == "hash":
        return hashlib.sha256(text.encode()).hexdigest(),"python","SHA-256 of supplied bytes"
    if op == "search":
        return [i for i,line in enumerate(text.splitlines(),1) if d["needle"] in line],"python","literal search and line numbers"
    if op in ("ast","code_metadata"):
        return ast_metadata(text),"python","AST node names"
    if op == "dependencies":
        return dependency_names(text),"python","parsed TOML dependency keys"
    if op == "config":
        cfg=tomllib.loads(text)
        return (cfg.get("host")=="127.0.0.1" and type(cfg.get("port")) is int and 1024<=cfg["port"]<=65535),"python","typed loopback configuration"
    if op in ("logs","log_category"):
        return prefixes(text,"ERROR "),"python","explicit error-level records"
    if op == "test":
        obj=json_mapping(text)
        return (all(type(v) is int for v in obj.values()) and sum(obj.values())==d["total"]),"python","executed invariant over parsed data"
    if op == "classify":
        labels=prefixes(text,"Queue: ")
        return (labels[0] if len(labels)==1 else None),"python","explicit source label"
    if op in ("summary","documentation"):
        return prefixes(text,"Decision: " if op=="summary" else "Requirement: "),"python","extractive sentence provenance"
    if op == "keywords":
        tags=prefixes(text,"Tags: ")
        return sorted(set(TOKEN.findall(" ".join(tags)))),"python","declared source tags"
    raise ValueError("unsupported operation")

class Cache:
    def __init__(self, workspace, state=STATE):
        self.scope=str(Path(workspace).resolve())
        self.root=Path(state)/digest(self.scope)
        self.root.mkdir(parents=True,exist_ok=True,mode=0o700)
        self.db=self.root/"verified.sqlite3"
        with sqlite3.connect(self.db) as db:
            db.execute("CREATE TABLE IF NOT EXISTS verified (key TEXT PRIMARY KEY, blob TEXT NOT NULL, expires REAL NOT NULL)")
        self.db.chmod(0o600)

    def key(self, req, revision=REVISION):
        return digest({"workspace":self.scope,"engine":REVISION,"revision":revision,
                       "task":req.model_dump(exclude={"id"})})

    def get(self,key):
        with sqlite3.connect(self.db) as db:
            row=db.execute("SELECT blob FROM verified WHERE key=? AND expires>?",(key,time.time())).fetchone()
        if row is None:
            return None
        name=row[0]
        if not re.fullmatch(r"[0-9a-f]{64}",name):
            return None
        try:
            raw=(self.root/name).read_bytes()
        except FileNotFoundError:
            return None
        return (json.loads(raw),name) if hashlib.sha256(raw).hexdigest()==name else None

    def artifact(self,evidence):
        raw=canonical(evidence)
        handle=hashlib.sha256(raw).hexdigest()
        tmp=self.root/f".{os.getpid()}-{time.monotonic_ns()}"
        try:
            with tmp.open("xb") as fd:
                fd.write(raw)
            tmp.chmod(0o600)
            tmp.replace(self.root/handle)
        finally:
            tmp.unlink(missing_ok=True)
        return handle

    def put(self,key,evidence,ttl):
        handle=self.artifact(evidence)
        with sqlite3.connect(self.db) as db:
            db.execute("INSERT OR REPLACE INTO verified VALUES (?,?,?)",(key,handle,time.time()+ttl))
        return handle

def execute(req, use_cache=True):
    if req.risk=="high":
        return Reply(id=req.id,route="gpt",status="needs_gpt",error="risk requires primary review")
    start=time.perf_counter_ns()
    cache=Cache(ROOT)
    key=cache.key(req)
    hit=cache.get(key) if use_cache else None
    if hit:
        evidence,handle=hit
        return Reply(id=req.id,route="cache",status="verified",result=evidence["result"],evidence=handle)
    try:
        result,route,method=compute(req)
    except PermissionError as error:
        return Reply(id=req.id,route="policy",status="rejected",error=str(error))
    except (KeyError,ValueError,TypeError,SyntaxError,csv.Error,sqlite3.Error,OSError,subprocess.SubprocessError) as error:
        return Reply(id=req.id,route="gpt",status="needs_gpt",error=type(error).__name__)
    if result is None:
        return Reply(id=req.id,route="gpt",status="needs_gpt",error="no deterministic source proof")
    evidence={"input":digest(req.model_dump(exclude={"id"})),"result":result,"validator":method,
              "processor":route,"engine":REVISION,"compute_ns":time.perf_counter_ns()-start}
    handle=cache.put(key,evidence,300 if req.op in ("logs","log_category") else 3600) if use_cache else cache.artifact(evidence)
    return Reply(id=req.id,route=route,status="verified",result=result,evidence=handle)
