"""Verify malformed MCP input does not prevent a subsequent initialization."""
import asyncio
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

async def main():
    with (ROOT/"reports/hir-mcp-wire-stderr.log").open("w") as err:
        p=await asyncio.create_subprocess_exec(sys.executable,str(ROOT/"worker.py"),"serve",
            stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE,stderr=err)
    try:
        p.stdin.write(b"{malformed-json\n")
        init={"jsonrpc":"2.0","id":142,"method":"initialize","params":{
            "protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"hir-wire-audit","version":"0.1"}}}
        p.stdin.write((json.dumps(init)+"\n").encode())
        await p.stdin.drain()
        observed=[]
        async with asyncio.timeout(8):
            while True:
                line=await p.stdout.readline()
                assert line
                response=json.loads(line)
                observed.append(response)
                if response.get("id")==142:
                    break
        assert "protocolVersion" in response["result"]
        print(json.dumps({"reinitialized_after_malformed_frame":True,"protocol":response["result"]["protocolVersion"],
                          "frames_before_initialization":len(observed)-1}))
    finally:
        p.stdin.close()
        try:
            await asyncio.wait_for(p.wait(),5)
        except asyncio.TimeoutError:
            p.terminate()
            await p.wait()

if __name__=="__main__":
    asyncio.run(main())
