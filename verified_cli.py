"""Use the production verified MCP interface from Work."""
import asyncio
import json
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from verified import ROOT, Request

async def run(requests):
    params=StdioServerParameters(command=sys.executable,args=[str(ROOT/"worker.py"),"serve"])
    async with stdio_client(params) as (rd,wr):
        async with ClientSession(rd,wr) as client:
            await client.initialize()
            for request in requests:
                result=await client.call_tool("verified_compute",{"request":request.model_dump()})
                if result.isError:
                    raise RuntimeError(str(result.content))
                print(json.dumps(result.structuredContent,ensure_ascii=False))

if __name__=="__main__":
    asyncio.run(run(Request.model_validate_json(line) for line in sys.stdin if line.strip()))
