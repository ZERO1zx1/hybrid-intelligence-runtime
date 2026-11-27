"""Run concrete release review tasks through the supported Work MCP boundary."""
import asyncio
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT=Path(__file__).resolve().parent
FILES=("Cargo.toml","Cargo.lock","worker.py","verified.py","operations.py","adaptive.py",
       "src/main.rs","src/bin/verified-compute.rs","dashboard.html","bootstrap.sh",
       "training/train_smoke.py","training/eval_gguf.py","training/provenance.py",
       "training/gate.json","models.json","requirements.lock","README.md","V10.2.md",
       "training/V11.md","training/inputs.sha256")
CHECKS=(
    ("src/main.rs",'127.0.0.1'),("src/main.rs","try_acquire"),("src/main.rs","kill_on_drop"),
    ("worker.py","httpx.AsyncClient"),("verified.py","subprocess.run"),("operations.py","PRAGMA foreign_keys"),
    ("operations.py","BEGIN IMMEDIATE"),("operations.py","source UNINDEXED"),
    ("training/train_smoke.py","changed_elements"),("training/train_smoke.py","optimizer.step"),
    ("training/provenance.py","normalized_sha256"),("training/eval_gguf.py","stdio_client"),
)
async def main():
    jobs=[]
    for path in FILES:
        raw=(ROOT/path).read_bytes()
        reference=subprocess.check_output(["sha256sum",str(ROOT/path)],text=True).split()[0]
        if len(raw)<=12000:
            jobs.append(({"id":"sha/"+path,"op":"hash","data":{"text":raw.decode()}},reference))
    for path,needle in CHECKS:
        text=(ROOT/path).read_text()
        reference=subprocess.run(["rg","-n","-F","--",needle,str(ROOT/path)],text=True,capture_output=True,check=False)
        if len(text.encode())<=12000:
            jobs.append(({"id":"search/"+path+"/"+str(len(jobs)),"op":"search","data":{"text":text,"needle":needle}},[int(l.split(":",1)[0]) for l in reference.stdout.splitlines()]))
    deps=["axum","clap","futures-util","reqwest","serde","serde_json","sysinfo","tokio","tracing","tracing-subscriber"]
    jobs.append(({"id":"manifest/dependencies","op":"dependencies","data":{"text":(ROOT/"Cargo.toml").read_text()}},deps))
    jobs.append(({"id":"model/engine-revision","op":"json","data":{"text":(ROOT/"models.json").read_text(),"keys":["engine_revision"]}},{"engine_revision":"a07831a0081f00077b3cf676514c45e34167126c"}))
    args=StdioServerParameters(command=sys.executable,args=[str(ROOT/"worker.py"),"serve"])
    async with stdio_client(args) as (rd,wr):
        async with ClientSession(rd,wr) as client:
            init=await client.initialize()
            tools=await client.list_tools()
            print(json.dumps({"protocol":init.protocolVersion,"tools":[t.name for t in tools.tools]}))
            for job,reference in jobs:
                started=time.perf_counter_ns()
                reply=await client.call_tool("verified_compute",{"request":job})
                answer=reply.structuredContent or {}
                correct=answer.get("status")=="verified" and answer.get("result")==reference
                print(json.dumps({"task":job["id"],"correct":correct,"actual":answer,
                                  "latency_ms":(time.perf_counter_ns()-started)/1e6,"bytes":len(reply.model_dump_json().encode())}))
                assert correct,job["id"]
            for query in ("rollback checkpoint","inference cache","semantic validation","memory threshold"):
                reply=await client.call_tool("documentation_search",{"query":query})
                hits=(reply.structuredContent or {}).get("sources",[])
                for hit in hits:
                    raw=(ROOT/hit["source"]).read_bytes()
                    assert hashlib.sha256(raw).hexdigest()==hit["sha256"]
                    assert raw.decode().splitlines()[hit["line"]-1].startswith(hit["text"])
                print(json.dumps({"task":"docs/"+query,"correct":bool(hits),"actual":hits}))
                assert hits
            for tool,kwargs in (("runtime_metrics",{}),("task_history",{"task_id":"manifest/dependencies"})):
                reply=await client.call_tool(tool,kwargs)
                print(json.dumps({"tool":tool,"actual":reply.structuredContent,"error":reply.isError}))
                assert not reply.isError and reply.structuredContent
if __name__=="__main__":
    asyncio.run(main())
