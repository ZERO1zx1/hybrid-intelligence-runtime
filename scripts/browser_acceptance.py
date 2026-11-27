"""Browser-only acceptance with a controlled slow loopback inference fixture."""
import asyncio, os, signal, sys, tempfile
from pathlib import Path
import httpx

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from queue_probe import BACKEND

async def main():
    binary=os.environ.get("HIR_CHROMIUM_PATH","/tmp/chromium")
    playwright=os.environ.get("HIR_PLAYWRIGHT_CORE",str(ROOT.parent/"browser-lab/node_modules/playwright-core"))
    with tempfile.TemporaryDirectory() as d:
        model=Path(d)/"model"
        model.touch()
        mock=Path(d)/"test-backend"
        mock.write_text("#!"+sys.executable+"\n"+BACKEND.replace("('active','active-cancel')","('active','active-cancel','studio task')").replace(".65 if","1.8 if"))
        mock.chmod(0o700)
        gateway=await asyncio.create_subprocess_exec("target/debug/v10-runtime","--model",str(model),"--task-journal",str(Path(d)/"gateway.sqlite3"),"--binary",str(mock),
            "--port","18224","--backend-port","18225","--restart-limit","0",stdout=asyncio.subprocess.DEVNULL)
        try:
            async with httpx.AsyncClient(trust_env=False,timeout=1) as c:
                for _ in range(30):
                    try:
                        if (await c.get("http://127.0.0.1:18224/health")).is_success:
                            break
                    except httpx.TransportError:
                        pass
                    await asyncio.sleep(.1)
                else:
                    raise RuntimeError("fixture unavailable")
            browser=await asyncio.create_subprocess_exec("node","scripts/probe_studio.cjs",
                env={**os.environ,"HIR_CHROMIUM_PATH":binary,"HIR_PLAYWRIGHT_CORE":playwright,
                     "HIR_STUDIO_URL":"http://127.0.0.1:18224"})
            try:
                assert await asyncio.wait_for(browser.wait(),35)==0
            except asyncio.TimeoutError:
                browser.terminate()
                await browser.wait()
                raise
        finally:
            gateway.send_signal(signal.SIGTERM)
            await asyncio.wait_for(gateway.wait(),8)

if __name__=="__main__":
    asyncio.run(main())
