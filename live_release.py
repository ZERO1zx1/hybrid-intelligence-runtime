"""End-to-end release checks against real loopback inference processes."""
import asyncio
import hashlib
import json
import os
import re
import signal
import time
from pathlib import Path

import httpx

ROOT=Path(__file__).resolve().parent
BUILD=ROOT/"target/debug/v10-runtime"
LLAMA=ROOT.parent/"qwen-benchmark/build/bin/llama-server"
SMALL=ROOT.parent/"qwen-benchmark/Qwen3-1.7B-Q4_K_M.gguf"
LARGE=ROOT.parent/"v10/Qwen3-4B-Q4_K_M.gguf"
ADAPTER=ROOT/"training/adapter.gguf"
if not LLAMA.is_file():
    LLAMA=ROOT/"llama-build/bin/llama-server"
if not SMALL.is_file():
    SMALL=ROOT/"Qwen3-1.7B-Q4_K_M.gguf"
if not LARGE.is_file():
    LARGE=ROOT/"Qwen3-4B-Q4_K_M.gguf"

LLAMA=Path(os.environ.get("HIR_LLAMA_SERVER", LLAMA))
SMALL=Path(os.environ.get("HIR_SMALL_MODEL", SMALL))
LARGE=Path(os.environ.get("HIR_LARGE_MODEL", LARGE))

async def test(model,stage,adapter=False,crash=False):
    log=ROOT/"reports"/f"hir-continuation-serve-{stage}.log"
    cmd=[str(BUILD),"--binary",str(LLAMA),"--model",str(model),"--context","1024","--restart-limit","1"]
    if adapter:
        cmd+=["--experimental-adapter","--lora",str(ADAPTER)]
    started=time.perf_counter()
    with log.open("w") as stream:
        proc=await asyncio.create_subprocess_exec(*cmd,stdout=stream,stderr=stream)
    async with httpx.AsyncClient(base_url="http://127.0.0.1:18094",trust_env=False,timeout=45) as client:
        async def ready():
            async with asyncio.timeout(40):
                while True:
                    assert proc.returncode is None, log.read_text()[-500:]
                    try:
                        health=await client.get("/health",timeout=.8)
                        if health.is_success:
                            return health.json()
                    except httpx.TransportError:
                        pass
                    await asyncio.sleep(.2)
        try:
            health=await ready()
            startup=time.perf_counter()-started
            registry=(await client.get("/models")).json()
            assert registry["configured_model_provenance_verified"]
            assert not registry["automatic_adapter_activation"]
            dashboard=await client.get("/")
            assert dashboard.is_success and "Refresh status" in dashboard.text and "fetch('/health'" in dashboard.text
            if stage=="base-small" and os.environ.get("HIR_RUN_LEGACY_BROWSER")=="1":
                with open(ROOT/"reports/dashboard-js.json","w") as node_output:
                    node=await asyncio.create_subprocess_exec("node",str(ROOT/"dashboard_probe.cjs"),stdout=node_output)
                    assert await asyncio.wait_for(node.wait(),15)==0
                with open(ROOT/"reports/browser-dom.html","w") as out, open(ROOT/"reports/browser.log","w") as err:
                    try:
                        browser=await asyncio.create_subprocess_exec("chromium","--headless","--disable-gpu",
                                 "--user-data-dir=/tmp/v111-browser-profile","--virtual-time-budget=3000",
                                 "--dump-dom","http://127.0.0.1:18094/",stdout=out,stderr=err)
                        try:
                            await asyncio.wait_for(browser.wait(),15)
                        except asyncio.TimeoutError:
                            browser.terminate()
                            await browser.wait()
                    except FileNotFoundError:
                        pass
            payload={"messages":[{"role":"user","content":"Return JSON with status set to ready."}],
                     "max_tokens":24,"temperature":0,"chat_template_kwargs":{"enable_thinking":False},
                     "response_format":{"type":"json_object","schema":{"type":"object",
                         "properties":{"status":{"type":"string","enum":["ready"]}},
                         "required":["status"],"additionalProperties":False}}}
            start=time.perf_counter()
            response=await client.post("/v1/chat/completions",json=payload)
            response.raise_for_status()
            latency=time.perf_counter()-start
            data=response.json()
            answer=json.loads(data["choices"][0]["message"]["content"])
            assert answer=={"status":"ready"},(stage,answer)
            usage=data["usage"]
            assert 0 < usage["completion_tokens"] <= payload["max_tokens"]
            assert not data["choices"][0]["message"].get("reasoning_content")
            thinking=await client.post("/v1/chat/completions",json={
                "messages":[{"role":"user","content":"What is 11 plus 13? Think before answering."}],
                "max_tokens":16,"temperature":0,"chat_template_kwargs":{"enable_thinking":True}})
            thinking.raise_for_status()
            thought=thinking.json()
            thought_tokens=thought["usage"]["completion_tokens"]
            assert 0 < thought_tokens <= 16
            reasoning=thought["choices"][0]["message"].get("reasoning_content")
            assert reasoning or "<think>" in thought["choices"][0]["message"].get("content", "")
            timings=data.get("timings",{})
            bad=await client.post("/v1/chat/completions",json={**payload,"max_tokens":257})
            malformed=await client.post("/v1/chat/completions",content="{",headers={"Content-Type":"application/json"})
            oversize=await client.post("/v1/chat/completions",content=" "*33000,headers={"Content-Type":"application/json"})
            assert (bad.status_code,malformed.status_code,oversize.status_code)==(400,400,413)
            pid=int(re.findall(r"pid=Some\((\d+)\)",log.read_text())[-1])
            rss=int(re.search(r"VmHWM:\s+(\d+)",Path(f"/proc/{pid}/status").read_text())[1])
            restarted=None
            if crash:
                # PID is the owned child reported by the supervisor started above.
                os.kill(pid,signal.SIGTERM)
                async with asyncio.timeout(15):
                    while len(re.findall(r"pid=Some\((\d+)\)",log.read_text()))<2:
                        await asyncio.sleep(.1)
                restarted=int(re.findall(r"pid=Some\((\d+)\)",log.read_text())[-1])
                assert restarted!=pid
                await ready()
                control=await client.post("/v1/chat/completions",json=payload)
                control.raise_for_status()
                assert json.loads(control.json()["choices"][0]["message"]["content"])=={"status":"ready"}
            receipt={"stage":stage,"startup_seconds":startup,"request_seconds":latency,"answer":answer,
                       "peak_rss_kib":rss,"initial_child_pid":pid,"restart_child_pid":restarted,
                       "checksum_verified":True,"context":1024,"threads":8,
                       "structured_tokens":usage["completion_tokens"],"thinking_tokens":thought_tokens,
                       "thinking_observed":True,"output_tokens_per_second":timings.get("predicted_per_second"),
                       "health":health,"dashboard_http":dashboard.status_code,"invalid":[400,400,413]}
        finally:
            if proc.returncode is None:
                proc.send_signal(signal.SIGTERM)
                await asyncio.wait_for(proc.wait(),timeout=8)
        assert proc.returncode==0
        assert not Path(f"/proc/{restarted or pid}").exists()
        receipt["shutdown_exit"]=proc.returncode
        print(json.dumps(receipt),flush=True)

async def main():
    await test(SMALL,"base-small",crash=True)
    await test(LARGE,"base-large",crash=True)
    await test(SMALL,"adapter-experimental",adapter=True)
    await test(SMALL,"rollback")
    cmd=[str(BUILD),"--binary",str(LLAMA),"--model",str(SMALL),"--lora",str(ADAPTER)]
    proc=await asyncio.create_subprocess_exec(*cmd,stderr=asyncio.subprocess.PIPE)
    _,err=await proc.communicate()
    assert proc.returncode!=0 and b"not approved" in err
    print(json.dumps({"stage":"default_adapter_denial","exit":proc.returncode}),flush=True)

if __name__=="__main__":
    asyncio.run(main())
