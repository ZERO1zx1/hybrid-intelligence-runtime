import asyncio
import sys
import uuid

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from verified import ROOT

def test_concurrent_calls_and_restart_history():
    async def check():
        request_id="test-"+uuid.uuid4().hex
        params=StdioServerParameters(command=sys.executable,args=[str(ROOT/"worker.py"),"serve"])
        async with stdio_client(params) as (read,write):
            async with ClientSession(read,write) as session:
                info=await session.initialize()
                assert info.protocolVersion
                results=await asyncio.gather(*(session.call_tool("verified_compute",
                    {"request":{"id":request_id,"op":"sum","data":{"values":[1,i]}}}) for i in range(4)))
                assert [r.structuredContent["result"] for r in results]==[1,2,3,4]
                malformed=await session.call_tool("verified_compute",
                    {"request":{"id":request_id,"op":"arbitrary_shell","data":{}}})
                assert malformed.isError
        async with stdio_client(params) as (read,write):
            async with ClientSession(read,write) as session:
                await session.initialize()
                history=await session.call_tool("task_history",{"task_id":request_id})
                assert len(history.structuredContent["attempts"])==4
    asyncio.run(check())
