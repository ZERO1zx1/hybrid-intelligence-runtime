"""Exercise request bounds with a deliberately slow localhost test backend."""
import asyncio
import json
import signal
import sys
import tempfile
from pathlib import Path

import httpx

FAKE = """import argparse,time
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
p=argparse.ArgumentParser()
p.add_argument('--port',type=int)
args,_=p.parse_known_args()
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
    def do_POST(self):
        time.sleep(1)
        self.send_response(200)
        self.end_headers()
ThreadingHTTPServer(('127.0.0.1',args.port),Handler).serve_forever()
"""

async def main():
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp)
        fake=root/"fixture"
        fake.write_text("#!"+sys.executable+"\n"+FAKE)
        fake.chmod(0o700)
        model=root/"bounded-test-model"
        model.touch()
        binary=Path("target/debug/v10-runtime").resolve()
        proc=await asyncio.create_subprocess_exec(str(binary),"--model",str(model),"--binary",str(fake),
            "--port","18204","--backend-port","18205","--restart-limit","0","--timeout-ms","450","--max-waiting","0",
            stdout=asyncio.subprocess.DEVNULL,stderr=asyncio.subprocess.DEVNULL)
        try:
            async with httpx.AsyncClient(base_url="http://127.0.0.1:18204",trust_env=False,timeout=3) as client:
                for _ in range(30):
                    try:
                        if (await client.get("/health")).is_success:
                            break
                    except httpx.TransportError:
                        pass
                    await asyncio.sleep(.1)
                else:
                    raise AssertionError("test backend unavailable")
                data=dict(messages=[{"role":"user","content":"fixture"}],max_tokens=10,
                          temperature=0,chat_template_kwargs={})
                def post():
                    return client.post("/v1/chat/completions",json=data)
                first=asyncio.create_task(post())
                await asyncio.sleep(.15)
                second=await post()
                timed=await first
                assert (second.status_code,timed.status_code)==(429,504)
                cancelled=asyncio.create_task(post())
                await asyncio.sleep(.1)
                cancelled.cancel()
                try:
                    await cancelled
                except asyncio.CancelledError:
                    pass
                await asyncio.sleep(.5)
                after=await post()
                assert after.status_code==504
                print(json.dumps({"overload_http":second.status_code,"timeout_http":timed.status_code,
                      "client_cancelled":cancelled.cancelled(),"slot_released_after_cancel_or_timeout":True}))
        finally:
            proc.send_signal(signal.SIGTERM)
            await asyncio.wait_for(proc.wait(),timeout=8)
        assert proc.returncode==0

if __name__=="__main__":
    asyncio.run(main())
