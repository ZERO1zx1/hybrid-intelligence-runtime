"""Real stdio candidate gate, sentinel OOD and optional 20-case artifact parity."""
import asyncio, hashlib, json, os, statistics, sys, time
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT.parent/"v11"
if not (DATA/"test.jsonl").is_file():
    DATA=ROOT/"training"
def lines(path):
    return [json.loads(line) for line in path.read_text().splitlines()]

async def main():
    model=ROOT/".v102-state/banking-intent.npz"
    digest=hashlib.sha256(model.read_bytes()).hexdigest()
    kwargs=dict(command=sys.executable,args=[str(ROOT/"worker.py"),"serve"])
    async with stdio_client(StdioServerParameters(**kwargs)) as (rd,wr):
        async with ClientSession(rd,wr) as session:
            await session.initialize()
            disabled=await session.call_tool("banking_intent_candidate",{"text":"my card did not arrive"})
            actual=json.loads(disabled.content[0].text) if not disabled.structuredContent else disabled.structuredContent
            assert actual["status"]=="disabled"
    env={"HIR_EXPERIMENTAL_CLASSIFIER":"1","HIR_CLASSIFIER_SHA256":digest,"OPENBLAS_NUM_THREADS":"2"}
    baseline=json.loads((ROOT/"reports/retrieval-classifier-raw.json").read_text())["classifier"]
    threshold=json.loads((ROOT/"reports/retrieval-classifier.json").read_text())["classifier"]["threshold"]
    corpus=lines(DATA/"test.jsonl")[50:70]
    sentinel=["use CUDA to integrate a matrix","recipe for blueberry cheesecake","phase transition in perovskites",
              "xqzv jkmvx","track snow leopard population","how to set a Rust lifetime"]
    cases=corpus+[{"text":t} for t in sentinel]
    reports=[]
    async with stdio_client(StdioServerParameters(**kwargs,env=env)) as (rd,wr):
        async with ClientSession(rd,wr) as session:
            await session.initialize()
            for i,case in enumerate(cases):
                started=time.perf_counter()
                res=await session.call_tool("banking_intent_candidate",{"text":case["text"]})
                assert not res.isError,res
                obj=res.structuredContent or json.loads(res.content[0].text)
                reports.append({"index":i,"ood":i>=20,"latency_ms":(time.perf_counter()-started)*1000,"result":obj})
                if i<20:
                    reference=baseline[i]
                    assert reference["id"]==case["normalized_sha256"]
                    assert (obj["status"]=="candidate")== (reference["score"]>=threshold)
                    if obj["status"]=="candidate":
                        assert obj["label"]==reference["answer"]
    print(json.dumps({"default_disabled":True,"artifact_sha256":digest,"heldout_parity_cases":20,
          "median_mcp_ms":statistics.median(r["latency_ms"] for r in reports[1:]),
          "ood_rejected":sum(r["result"]["status"]=="abstained" for r in reports[20:]),
          "ood_total":len(sentinel),"cases":reports},indent=2))

if __name__=="__main__":
    asyncio.run(main())
