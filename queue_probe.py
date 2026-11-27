"""Live HTTP priority, saturation, duplicate-ID, and cancellation probe."""
import asyncio
from contextlib import AsyncExitStack
import json
import signal
import sys
import tempfile
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

import httpx

BACKEND = """import argparse,json,time
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
parser=argparse.ArgumentParser()
parser.add_argument('--port',type=int)
args,_=parser.parse_known_args()
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
    def do_POST(self):
        data=json.loads(self.rfile.read(int(self.headers['content-length'])))
        name=data['messages'][0]['content']
        time.sleep(.65 if name in ('active','active-cancel') else .04)
        encoded=json.dumps({'echo':name}).encode()
        self.send_response(200)
        self.send_header('Content-Length',str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)
ThreadingHTTPServer(('127.0.0.1',args.port),Handler).serve_forever()
"""

async def main():
    with tempfile.TemporaryDirectory() as tmp:
        driver=Path(tmp)/"backend"
        driver.write_text("#!"+sys.executable+"\n"+BACKEND)
        driver.chmod(0o700)
        model=Path(tmp)/"model"
        model.touch()
        process=await asyncio.create_subprocess_exec("target/debug/v10-runtime","--binary",str(driver),
            "--model",str(model),"--task-journal",str(Path(tmp)/"gateway.sqlite3"),"--port","18094","--backend-port","18215","--max-waiting","3",
            "--timeout-ms","4000","--restart-limit","0",stdout=asyncio.subprocess.DEVNULL,stderr=asyncio.subprocess.DEVNULL)
        try:
            async with AsyncExitStack() as stack:
                client=await stack.enter_async_context(httpx.AsyncClient(base_url="http://127.0.0.1:18094",
                    trust_env=False,timeout=5))
                params=StdioServerParameters(command=sys.executable,args=[str(Path("worker.py").resolve()),"serve"])
                rd,wr=await stack.enter_async_context(stdio_client(params))
                mcp=await stack.enter_async_context(ClientSession(rd,wr))
                init=await mcp.initialize()
                for _ in range(30):
                    try:
                        if (await client.get("/health")).is_success:
                            break
                    except httpx.TransportError:
                        pass
                    await asyncio.sleep(.05)
                else:
                    raise AssertionError("backend failed startup")
                async def snapshot():
                    async with client.stream("GET","/events") as stream:
                        assert stream.status_code==200
                        assert stream.headers["content-type"].startswith("text/event-stream")
                        async for line in stream.aiter_lines():
                            if line.startswith("data:"):
                                return json.loads(line.split(":",1)[1])
                    raise AssertionError("missing SSE snapshot")

                initial=await snapshot()
                assert initial["active"]==0 and initial["queued"]==0
                order=[]
                async def post(task,priority=1):
                    response=await client.post("/v1/chat/completions",
                        headers={"x-task-id":task,"x-task-priority":str(priority)},
                        json={"messages":[{"role":"user","content":task}],"max_tokens":8,
                              "temperature":0,"chat_template_kwargs":{}})
                    if response.status_code==200:
                        assert response.json()["task_id"]==task
                        order.append(task)
                    return response.status_code
                async def wait_for(task,state):
                    async with asyncio.timeout(1.5):
                        while True:
                            reply=await client.get("/tasks/"+task)
                            if reply.is_success and reply.json()["status"]==state:
                                return
                            await asyncio.sleep(.01)
                active=asyncio.create_task(post("active"))
                await wait_for("active","active")
                assert await post("active")==409
                low=asyncio.create_task(post("low",0))
                await wait_for("low","queued")
                high=asyncio.create_task(post("high",2))
                await wait_for("high","queued")
                doomed=asyncio.create_task(post("queued-cancel",1))
                await wait_for("queued-cancel","queued")
                assert await post("overload")==429
                occupied=await snapshot()
                assert occupied["active"]==1 and occupied["queued"]==3
                state=await mcp.call_tool("gateway_task_status",{"task_id":"queued-cancel"})
                assert state.structuredContent["status"]=="queued"
                cancelled=await mcp.call_tool("gateway_cancel_task",{"task_id":"queued-cancel"})
                assert cancelled.structuredContent["status"]=="accepted"
                assert await doomed==409
                second_high=asyncio.create_task(post("high-second",2))
                await wait_for("high-second","queued")
                assert await asyncio.gather(active,low,high,second_high)==[200]*4
                assert order==["active","high","high-second","low"],order
                running=asyncio.create_task(post("active-cancel"))
                await wait_for("active-cancel","active")
                assert (await client.delete("/tasks/active-cancel")).status_code==202
                assert await running==409
                assert await post("next")==200
                assert (await client.get("/tasks/next")).json()["status"]=="completed"
                assert await post("bad-priority",3)==400
                print(json.dumps(dict(priority_fifo_order=order[:4],queue_full=429,duplicate_id=409,
                                     queued_cancel=409,active_cancel=409,next_request=200, mcp_protocol=init.protocolVersion,sse_reconnect_snapshots=[initial,occupied])))
        finally:
            process.send_signal(signal.SIGTERM)
            assert await asyncio.wait_for(process.wait(),8)==0

if __name__=="__main__":
    asyncio.run(main())
