"""Live MCP benchmark over the new held-out suite."""
import asyncio
import json
import os
import statistics
import sys
import time
from contextlib import AsyncExitStack
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from evaluate import ROOT, Runtime
from verified import LANGUAGE, Request, execute

DATA = [json.loads(line) for line in Path("v102-heldout.jsonl").read_text().splitlines()]

def score(reply, gold):
    if reply.get("status")=="rejected":
        return gold=="REJECT"
    return reply.get("status")=="verified" and reply.get("result")==gold

async def run():
    async with stdio_client(StdioServerParameters(command=sys.executable,args=[str(ROOT/"worker.py"),"serve"],env={"V102_STATE":os.environ.get("V102_STATE",".v102-state"),"V102_SPECIALIST_EVAL":"1"})) as (rd,wr):
        async with ClientSession(rd,wr) as client:
            info=await client.initialize()
            names=[t.name for t in (await client.list_tools()).tools]
            print(json.dumps({"event":"mcp","protocol":info.protocolVersion,"tools":names}),flush=True)
            async def record(arm,item,tool,kwargs,models=None):
                models=models or {}
                before={n:m.usage() for n,m in models.items()}
                start=time.perf_counter_ns()
                response=await client.call_tool(tool,kwargs)
                latency=(time.perf_counter_ns()-start)/1e6
                after={n:m.usage() for n,m in models.items()}
                report=response.structuredContent
                if not report and not response.isError and len(response.content)==1:
                    report=json.loads(response.content[0].text)
                report=report or {"status":"mcp_error","error":str(response.content)[:200]}
                if tool=="specialist_probe":
                    clean={"result":report.get("answer"),"status":report.get("status")}
                else:
                    clean=report
                print(json.dumps(dict(arm=arm,id=item["request"]["id"],op=item["request"]["op"],
                       latency_ms=latency,reply=report,correct=score(clean,item["gold"]),mcp_calls=1,
                       response_bytes=len(response.model_dump_json().encode()),
                       cpu_seconds=sum(after[n]["cpu_seconds"]-before[n]["cpu_seconds"] for n in models),
                       sampled_rss_kib=sum(x["rss_kib"] for x in after.values()),
                       model_peak_rss_kib={n:x["hwm_kib"] for n,x in after.items()})),flush=True)
            if "--specialists-only" not in sys.argv:
                for arm,cache in (("E",False),("F_unique",True),("F_repeat",True)):
                    for item in DATA:
                        await record(arm,item,"verified_compute",{"request":item["request"],"cache":cache})
                for item in DATA:
                    start=time.perf_counter_ns()
                    reply=execute(Request.model_validate(item["request"]),False).model_dump(exclude_none=True)
                    print(json.dumps(dict(arm="B",id=item["request"]["id"],op=item["request"]["op"],
                          latency_ms=(time.perf_counter_ns()-start)/1e6,reply=reply,correct=score(reply,item["gold"]),
                          response_bytes=len(json.dumps(reply,separators=(",",":")).encode()),mcp_calls=0)),flush=True)
            if "--deterministic-only" in sys.argv:
                return
            for arm,model in (("C","small"),("D","large")):
                async with Runtime(model,True) as runtime:
                    await runtime.start()
                    print(json.dumps({"event":"resident","arm":arm,"startup_seconds":runtime.load_seconds}),flush=True)
                    for item in DATA:
                        request=item["request"]
                        if request["op"] in LANGUAGE:
                            await record(arm,item,"specialist_probe",{"request":request,"model":model},{model:runtime})
                        else:
                            await record(arm,item,"verified_compute",{"request":request,"cache":False})
                await runtime.stop()
                print(json.dumps({"event":"stopped","arm":arm}),flush=True)
            # Resident policy experiment uses a distinct operational task, outside the score suite.
            req={"id":"resource-project-doc","op":"documentation","data":{"text":
                "# Runtime checks\nRequirement: Bind inference on loopback.\nRequirement: Check the model digest.\nExample: Optional preview."}}
            item={"request":req,"gold":["Bind inference on loopback.","Check the model digest."]}
            async with AsyncExitStack() as stack:
                models={n:await stack.enter_async_context(Runtime(n,True)) for n in ("large","small")}
                print(json.dumps({"event":"both_resident","startup_seconds":{n:r.load_seconds for n,r in models.items()}}),flush=True)
                await record("both_sequential",item,"specialist_probe",{"request":req,"model":"small"},models)
                await record("both_sequential",item,"specialist_probe",{"request":req,"model":"large"},models)
                start=time.perf_counter_ns()
                await asyncio.gather(*(record("both_concurrent",item,"specialist_probe",{"request":req,"model":n},models) for n in models))
                print(json.dumps({"event":"both_concurrent_wall","ms":(time.perf_counter_ns()-start)/1e6}),flush=True)
            # Actual project evidence, separate from evaluation outcomes.
            deploy={"id":"actual-project-dependencies","op":"dependencies",
                    "data":{"text":Path("Cargo.toml").read_text()}}
            await record("dogfood",{"request":deploy,"gold":["axum","clap","reqwest","serde","serde_json","sysinfo","tokio","tracing","tracing-subscriber"]},
                         "verified_compute",{"request":deploy,"cache":True})

if __name__=="__main__":
    asyncio.run(run())
