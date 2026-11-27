"""Smoke test base, candidate and rollback through the Rust supervisor."""
import asyncio
import json
import re
import signal
import time
from pathlib import Path

import httpx

ROOT=Path(__file__).resolve().parent
gateway=ROOT.parent/"target/debug/v10-runtime"
llama=ROOT.parent.parent/"qwen-benchmark/build/bin/llama-server"
base=ROOT.parent.parent/"qwen-benchmark/Qwen3-1.7B-Q4_K_M.gguf"
if not llama.is_file():
    llama=ROOT.parent/"llama-build/bin/llama-server"
if not base.is_file():
    base=ROOT.parent/"Qwen3-1.7B-Q4_K_M.gguf"

async def main():
    output=[]
    async with httpx.AsyncClient(trust_env=False,timeout=40) as client:
        for stage in ("base","adapter","rollback"):
            cmd=[str(gateway),"--binary",str(llama),"--model",str(base),"--context","1024"]
            if stage=="adapter":
                cmd+=["--experimental-adapter","--lora",str(ROOT/"adapter.gguf")]
            log=Path(f"probe-{stage}.log")
            started=time.perf_counter()
            with log.open("w") as stream:
                p=await asyncio.create_subprocess_exec(*cmd,stdout=stream,stderr=stream)
            try:
                async with asyncio.timeout(30):
                    while True:
                        if p.returncode is not None:
                            raise RuntimeError(log.read_text()[-1500:])
                        try:
                            if (await client.get("http://127.0.0.1:18094/health",timeout=.8)).is_success:
                                break
                        except httpx.TransportError:
                            pass
                        await asyncio.sleep(.2)
                ready=time.perf_counter()
                pid=int(re.search(r"pid=Some\((\d+)\)",log.read_text())[1])
                request={"messages":[{"role":"user","content":"Return only the label card_arrival."}],
                     "temperature":0,"max_tokens":14,"chat_template_kwargs":{"enable_thinking":False}}
                first=time.perf_counter()
                response=await client.post("http://127.0.0.1:18094/v1/chat/completions",json=request)
                response.raise_for_status()
                answer=response.json()["choices"][0]["message"]["content"]
                status=Path(f"/proc/{pid}/status").read_text()
                peak=int(re.search(r"VmHWM:\s+(\d+)",status)[1])
                output.append(dict(stage=stage,startup_seconds=ready-started,latency_seconds=time.perf_counter()-first,
                                  peak_rss_kib=peak,answer=answer))
            finally:
                if p.returncode is None:
                    p.send_signal(signal.SIGINT)
                    await asyncio.wait_for(p.wait(),timeout=8)
    print(json.dumps(dict(stages=output,rollback_answers_match=output[0]["answer"]==output[2]["answer"]),indent=2))
    assert output[0]["answer"]==output[2]["answer"]

if __name__=="__main__":
    asyncio.run(main())
