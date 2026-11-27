"""Score one-shot prompt, retrieval, and adapter inference over existing Work MCP."""
import asyncio
import json
import signal
import sys
import time
from pathlib import Path

import httpx
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from eval_spec import COUNT, MAX_TOKENS, Retrieval, label, prompt, rows, taxonomy

HERE=Path(__file__).resolve().parent
WORK=HERE.parent
LLAMA=HERE.parent.parent/"qwen-benchmark/build/bin/llama-server"
BASE=HERE.parent.parent/"qwen-benchmark/Qwen3-1.7B-Q4_K_M.gguf"
if not LLAMA.is_file():
    LLAMA=WORK/"llama-build/bin/llama-server"
if not BASE.is_file():
    BASE=WORK/"Qwen3-1.7B-Q4_K_M.gguf"

async def score(arms):
    test=rows("test")[:COUNT]
    retrieval=Retrieval()
    valid=set(taxonomy())
    async with httpx.AsyncClient(timeout=2,trust_env=False) as http:
        for arm in arms:
            if arm=="retrieval":
                for row in test:
                    start=time.perf_counter()
                    nearest=retrieval.neighbors(row["text"])
                    result=nearest[0]["category"] if nearest else ""
                    print(json.dumps(dict(arm=arm,id=row["normalized_sha256"],expected=row["category"],answer=result,
                        correct=result==row["category"],valid=result in valid,latency_ms=(time.perf_counter()-start)*1000)),flush=True)
                continue
            c=[str(WORK/"target/debug/v10-runtime"),"--model",str(BASE),"--binary",str(LLAMA),"--context","2048"]
            if arm=="adapter":
                c += ["--experimental-adapter","--lora",str(HERE/"adapter.gguf")]
            start=time.monotonic()
            with open(f"serve-{arm}.log","w") as log:
                runtime=await asyncio.create_subprocess_exec(*c,stdout=log,stderr=log)
            try:
                async with asyncio.timeout(40):
                    while True:
                        if runtime.returncode is not None:
                            raise RuntimeError(f"supervisor exited with {runtime.returncode}")
                        try:
                            if (await http.get("http://127.0.0.1:18094/health")).is_success:
                                break
                        except httpx.TransportError:
                            pass
                        await asyncio.sleep(.2)
                print(json.dumps(dict(event="startup",arm=arm,seconds=time.monotonic()-start)),flush=True)
                async with stdio_client(StdioServerParameters(command=str(WORK/".venv/bin/python"),
                         args=[str(WORK/"worker.py"),"serve"],env={"V10_LEGACY_EVAL":"1"})) as (read,write):
                    async with ClientSession(read,write) as mcp:
                        state=await mcp.initialize()
                        print(json.dumps(dict(event="mcp",arm=arm,protocol=state.protocolVersion)),flush=True)
                        for row in test:
                            full=prompt(row["text"],retrieval.neighbors(row["text"]) if arm=="rag" else ())
                            start=time.perf_counter()
                            reply=await mcp.call_tool("qwen_generate",{"task":{"text":full,"max_tokens":MAX_TOKENS}})
                            result=reply.structuredContent or {}
                            if reply.isError:
                                raise RuntimeError(str(reply.content)[:450])
                            answer=label(result["text"])
                            print(json.dumps(dict(arm=arm,id=row["normalized_sha256"],expected=row["category"],answer=answer,
                                  correct=answer==row["category"],valid=answer in valid,latency_ms=(time.perf_counter()-start)*1000,
                                  usage=result["usage"],timings=result["timings"],response_bytes=len(reply.model_dump_json().encode()))),flush=True)
            finally:
                if runtime.returncode is None:
                    runtime.send_signal(signal.SIGINT)
                    try:
                        await asyncio.wait_for(runtime.wait(),timeout=8)
                    except asyncio.TimeoutError:
                        runtime.kill()
                        await runtime.wait()

if __name__=="__main__":
    asyncio.run(score(sys.argv[1:] or ["retrieval","prompt","rag","adapter"]))
