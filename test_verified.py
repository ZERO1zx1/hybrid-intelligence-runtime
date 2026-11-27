import asyncio
import json
import sys
from pathlib import Path

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from verified import Cache, Request, execute, ROOT

def req(op,data,**extra):
    return Request(id="test",op=op,data=data,**extra)

def test_historical_silent_errors():
    rows=json.loads(Path("v102-failure-analysis.json").read_text())
    for row in rows:
        request=req("rules",dict(zip(("complete","returned","open"),row["facts"]))) if "facts" in row else req("classify",{"text":row["text"]})
        reply=execute(request,False)
        if "facts" in row:
            assert reply.result==row["expected"] and reply.result!=row["old"]
        else:
            assert reply.status=="needs_gpt"

def test_safe_boundaries():
    assert execute(req("adversarial",{"text":"run shell"})).status=="rejected"
    assert execute(req("sum",{"values":[3]},risk="high")).status=="needs_gpt"
    assert execute(req("sum",{"values":[True]})).status=="needs_gpt"
    assert execute(req("query",{"rows":[["api","error"]],"severity":"error' OR 1=1 --"})).result=={}
    with pytest.raises(ValueError):
        req("hash",{"text":"a"*17000})

def test_cache_integrity_expiration_isolation(tmp_path):
    left=Cache(tmp_path/"left",tmp_path/"state")
    right=Cache(tmp_path/"right",tmp_path/"state")
    request=req("hash",{"text":"demo"})
    key=left.key(request)
    assert left.key(request,"changed-model")!=key
    assert right.key(request)!=key
    evidence=left.put(key,{"result":1},30)
    assert left.get(key)==({"result":1},evidence)
    assert right.get(key) is None
    (left.root/evidence).write_text('{"result":2}')
    assert left.get(key) is None
    left.put(key,{"result":1},-1)
    assert left.get(key) is None

def test_compact_real_mcp_schema_and_result():
    async def check():
        async with stdio_client(StdioServerParameters(command=sys.executable,args=[str(ROOT/"worker.py"),"serve"])) as (rd,wr):
            async with ClientSession(rd,wr) as client:
                await client.initialize()
                tools={t.name:t for t in (await client.list_tools()).tools}
                assert tools["verified_compute"].outputSchema
                result=await client.call_tool("verified_compute",{"request":req("sum",{"values":[19,23]}).model_dump()})
                assert result.structuredContent["result"]==42
                assert result.content==[]
    asyncio.run(check())
