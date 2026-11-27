"""Run benchmark tasks through a real MCP session and managed V10 runtimes."""
import asyncio
import json
import os
import re
import signal
import sys
import time
from contextlib import AsyncExitStack
from pathlib import Path

import httpx
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parent
ENGINE = Path("llama-build/bin/llama-server")
if not ENGINE.is_file():
    ENGINE = Path("../qwen-benchmark/build/bin/llama-server")
SMALL = Path("Qwen3-1.7B-Q4_K_M.gguf")
if not SMALL.is_file():
    SMALL = Path("../qwen-benchmark/Qwen3-1.7B-Q4_K_M.gguf")
MODELS = {
    "small": (18104, SMALL),
    "large": (18106, Path("Qwen3-4B-Q4_K_M.gguf")),
}

class Runtime:
    def __init__(self, name, cache):
        self.name = name
        self.cache = cache
        self.process = None
        self.pid = None

    async def __aenter__(self):
        await self.start()
        return self

    async def __aexit__(self, *exc):
        await self.stop()

    async def start(self):
        if self.process is not None and self.process.returncode is None and self.pid:
            return
        port, model = MODELS[self.name]
        available = int(re.search(r"MemAvailable:\s+(\d+)", Path("/proc/meminfo").read_text())[1]) * 1024
        if available < model.stat().st_size + 2 * 1024**3:
            raise RuntimeError("insufficient observed free memory")
        logger = Path(f"v101-{self.name}-{int(self.cache)}.log")
        start = time.monotonic()
        with logger.open("w") as log:
            self.process = await asyncio.create_subprocess_exec(
                "target/debug/v10-runtime", "--binary", str(ENGINE),
                "--model", str(model), "--context", "1024", "--port", str(port),
                "--backend-port", str(port+1), *(["--cache"] if self.cache else []),
                stdout=log, stderr=log,
            )
        try:
            async with asyncio.timeout(25), httpx.AsyncClient(trust_env=False,timeout=1) as client:
                while True:
                    if self.process.returncode is not None:
                        raise RuntimeError(logger.read_text()[-2000:])
                    try:
                        response = await client.get(f"http://127.0.0.1:{port}/health")
                        if response.is_success:
                            self.pid = int(re.search(r"pid=Some\((\d+)\)", logger.read_text())[1])
                            self.load_seconds = time.monotonic()-start
                            return
                    except httpx.TransportError:
                        pass
                    await asyncio.sleep(.2)
        except BaseException:
            await self.stop()
            raise

    async def stop(self):
        process, self.process = self.process, None
        if process is not None and process.returncode is None:
            process.send_signal(signal.SIGINT)
            try:
                await asyncio.wait_for(process.wait(), timeout=8)
            except asyncio.TimeoutError:
                process.kill()
                await process.wait()
        self.pid = None

    def usage(self):
        fields = Path(f"/proc/{self.pid}/stat").read_text().rsplit(")",1)[1].split()
        values = Path(f"/proc/{self.pid}/status").read_text()
        return {"cpu_seconds":(int(fields[11])+int(fields[12]))/os.sysconf("SC_CLK_TCK"),
                "rss_kib":int(re.search(r"VmRSS:\s+(\d+)", values)[1]),
                "hwm_kib":int(re.search(r"VmHWM:\s+(\d+)", values)[1])}

async def run():
    rows = [json.loads(line) for line in Path("heldout.jsonl").read_text().splitlines()]
    strategies = sys.argv[1:] or ["small","large","adaptive","python"]
    with Path("v101-results.jsonl").open("a", buffering=1) as output:
        for strategy in strategies:
            names = {"small":["small"],"large":["large"],"adaptive":["large","small"],"python":[]}[strategy]
            async with AsyncExitStack() as stack:
                models = {name: await stack.enter_async_context(Runtime(name, True)) for name in names}
                for runtime in models.values():
                    pid = runtime.pid
                    await runtime.start()
                    assert runtime.pid == pid
                started = time.monotonic()
                rd,wr = await stack.enter_async_context(stdio_client(StdioServerParameters(
                    command=sys.executable,args=[str(ROOT/"worker.py"),"serve"],env={"V101_FIXED_BENCHMARK":"1"})))
                session = await stack.enter_async_context(ClientSession(rd,wr))
                initialization = await session.initialize()
                print(json.dumps({"event":"start","strategy":strategy,"mcp_init_ms":(time.monotonic()-started)*1000,
                                  "protocol":initialization.protocolVersion,
                                  "startup_seconds":{n:m.load_seconds for n,m in models.items()}}),file=output)
                for item in rows:
                    job = item["job"]
                    before = {n:m.usage() for n,m in models.items()}
                    start = time.monotonic()
                    response = await session.call_tool("qwen_adaptive",{"job":job,"strategy":strategy})
                    latency = (time.monotonic()-start)*1000
                    after = {n:m.usage() for n,m in models.items()}
                    result = response.structuredContent or {"status":"mcp_error","error":str(response.content)[:300]}
                    print(json.dumps(dict(strategy=strategy,id=job["id"],kind=job["kind"],result=result,
                        correct=result.get("status")=="ok" and result.get("answer")==item["gold"],
                        latency_ms=latency, mcp_calls=1, returned_bytes=len(response.model_dump_json().encode()),
                        cpu_seconds=sum(after[n]["cpu_seconds"]-before[n]["cpu_seconds"] for n in models),
                        combined_sampled_rss_kib=sum(x["rss_kib"] for x in after.values()),
                        backend_hwm_kib={n:x["hwm_kib"] for n,x in after.items()})),file=output)
            for runtime in models.values():
                await runtime.stop()
            print(json.dumps({"event":"stop","strategy":strategy,"idempotent":True}),file=output)

if __name__ == "__main__":
    asyncio.run(run())
