"""Exercise process transitions and measure a cold request after on-demand loading."""
import asyncio
import json
import time

import httpx

from evaluate import MODELS, Runtime

async def main():
    previous_stop = None
    sequence=[]
    payload={"messages":[{"role":"user","content":"Return the string local."}],
             "max_tokens":8,"temperature":0,"chat_template_kwargs":{"enable_thinking":False}}
    async with httpx.AsyncClient(trust_env=False,timeout=20) as client:
        for name in ("small","large","small"):
            start=time.perf_counter()
            runtime=Runtime(name,True)
            await runtime.start()
            before=runtime.usage()
            response=await client.post(f"http://127.0.0.1:{MODELS[name][0]}/v1/chat/completions",json=payload)
            response.raise_for_status()
            end=time.perf_counter()
            after=runtime.usage()
            await runtime.stop()
            await runtime.stop()
            stop=time.perf_counter()
            code=None
            try:
                code=(await client.get(f"http://127.0.0.1:{MODELS[name][0]}/health",timeout=1)).status_code
            except httpx.TransportError:
                pass
            assert code is None
            sequence.append(dict(model=name,startup_seconds=runtime.load_seconds,
                cold_task_seconds=end-start,stop_seconds=stop-end,
                seconds_since_prior_unload=end-previous_stop if previous_stop is not None else None,
                model_cpu_seconds=after["cpu_seconds"]-before["cpu_seconds"],peak_rss_kib=after["hwm_kib"]))
            previous_stop=stop
    print(json.dumps(sequence,indent=2))

if __name__=="__main__":
    asyncio.run(main())
