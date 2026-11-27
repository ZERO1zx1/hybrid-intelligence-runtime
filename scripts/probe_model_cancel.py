"""Observe real llama.cpp slot release after Work MCP cancels an active request."""
import asyncio,json,os,secrets,signal,sys,tempfile,time
from pathlib import Path
import httpx
from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT=Path(__file__).resolve().parents[1]

async def probe(directory):
    llama=ROOT.parent/"qwen-benchmark/build/bin/llama-server"
    model=ROOT.parent/"qwen-benchmark/Qwen3-1.7B-Q4_K_M.gguf"
    if not llama.exists():
        llama=ROOT/"llama-build/bin/llama-server"
        model=ROOT/"Qwen3-1.7B-Q4_K_M.gguf"
    llama=Path(os.environ.get("HIR_LLAMA_SERVER", llama))
    model=Path(os.environ.get("HIR_CANCEL_MODEL", os.environ.get("HIR_SMALL_MODEL", model)))
    key=secrets.token_hex(32)
    keyfile=directory/"key"
    keyfile.touch(mode=0o600)
    keyfile.write_text(key)
    log=ROOT/"reports"/("hir-continuation-model-cancel-"+model.stem+".log")
    with log.open("w") as f:
        supervisor=await asyncio.create_subprocess_exec("target/debug/v10-runtime","--binary",str(llama),
            "--model",str(model),"--backend-key-file",str(keyfile),
            "--task-journal",str(directory/"gateway.sqlite3"),"--context","1024","--restart-limit","0",stdout=f,stderr=f)
    async with httpx.AsyncClient(trust_env=False,timeout=5) as client:
        gateway="http://127.0.0.1:18094"
        backend="http://127.0.0.1:18095"
        async def ready():
            async with asyncio.timeout(35):
                while True:
                    if supervisor.returncode is not None:
                        raise RuntimeError("supervisor exited")
                    try:
                        if (await client.get(gateway+"/health",timeout=1)).is_success:
                            return
                    except httpx.TransportError:
                        pass
                    await asyncio.sleep(.1)
        async def slot(state):
            async with asyncio.timeout(4):
                while True:
                    resp=await client.get(backend+"/slots", headers={"Authorization":"Bearer "+key})
                    resp.raise_for_status()
                    if any(s.get("is_processing") is state for s in resp.json()):
                        return
                    await asyncio.sleep(.04)
        try:
            await ready()
            assert (await client.get(backend+"/slots")).status_code==401
            params=StdioServerParameters(command=sys.executable,args=[str(ROOT/"worker.py"),"serve"])
            async with stdio_client(params) as (rd,wr):
                async with ClientSession(rd,wr) as session:
                    await session.initialize()
                    request=asyncio.create_task(client.post(gateway+"/v1/chat/completions",timeout=25,
                        headers={"x-task-id":"actual-cancel"},
                        json={"messages":[{"role":"user","content":
                          "Write a long uninterrupted numbered list of 300 distinct fruit descriptions, one per line."}],
                              "max_tokens":256,"temperature":0,"chat_template_kwargs":{"enable_thinking":False}}))
                    await slot(True)
                    started=time.monotonic()
                    result=await session.call_tool("gateway_cancel_task",{"task_id":"actual-cancel"})
                    assert result.structuredContent["status"]=="accepted"
                    response=await request
                    assert response.status_code==409
                    await slot(False)
                    print(json.dumps({"model":model.name,"observed_processing_before_cancel":True,
                         "gateway_response":409,"direct_backend_access":401,"llama_slot_idle_ms":(time.monotonic()-started)*1000,
                         "scope":"one real non-streaming local inference request"}))
        finally:
            if supervisor.returncode is None:
                supervisor.send_signal(signal.SIGTERM)
                await asyncio.wait_for(supervisor.wait(),8)

if __name__=="__main__":
    with tempfile.TemporaryDirectory() as directory:
        asyncio.run(probe(Path(directory)))
