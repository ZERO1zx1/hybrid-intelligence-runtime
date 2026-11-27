"""Exercise a real gateway, SQLite journal, and SSE across a hard restart."""
import asyncio
import json
import signal
import sys
import tempfile
import time
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from queue_probe import BACKEND
from gateway_admin import export_events, open_readonly, snapshot, verify
from contextlib import closing
import sqlite3


async def wait_ready(client):
    async with asyncio.timeout(5):
        while True:
            try:
                if (await client.get("/health")).is_success:
                    return
            except httpx.TransportError:
                pass
            await asyncio.sleep(0.02)


async def main():
    started = time.perf_counter()
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        model = root / "model"
        model.touch()
        fixture = root / "backend"
        fixture.write_text("#!" + sys.executable + "\n" + BACKEND.replace(".65 if", "12 if"))
        fixture.chmod(0o700)
        journal = root / "gateway.sqlite3"

        async def start(port="18394", backend="18395"):
            return await asyncio.create_subprocess_exec(
                "target/debug/v10-runtime", "--model", str(model), "--binary", str(fixture),
                "--port", port, "--backend-port", backend, "--task-journal", str(journal),
                stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE,
            )

        async with httpx.AsyncClient(base_url="http://127.0.0.1:18394", timeout=5, trust_env=False) as client:
            first = await start()
            try:
                await wait_ready(client)
                competing = await start("18396", "18397")
                _, log = await asyncio.wait_for(competing.communicate(), 5)
                assert competing.returncode != 0 and b"task journal already owned" in log
                assert (await client.get("/health", headers={"host": "invalid.example:18394"})).status_code == 403
                cross_origin = await client.delete("/tasks/active", headers={"origin": "https://invalid.example"})
                assert cross_origin.status_code == 403
                assert cross_origin.json()["error"]["status"] == 403
                config = (await client.get("/config")).json()
                assert config["request_timeout_ms"] == 40000 and config["max_waiting"] == 8
                assert set(config) == {"max_waiting", "request_timeout_ms", "context", "threads",
                                       "restart_limit", "prompt_cache_enabled", "experimental_adapter_enabled"}
                assert (await client.get("/tasks/events?limit=101")).status_code == 400
                assert (await client.get("/events", headers={"last-event-id": "invalid"})).status_code == 400

                async def submit(identifier):
                    return await client.post("/v1/chat/completions", headers={"x-task-id": identifier},
                        json={"messages": [{"role": "user", "content": identifier}], "max_tokens": 8,
                              "temperature": 0, "chat_template_kwargs": {}})

                assert (await submit("completed")).status_code == 200
                pending = asyncio.create_task(submit("active"))
                async with asyncio.timeout(3):
                    while True:
                        reply = await client.get("/tasks/active")
                        if reply.is_success and reply.json()["status"] == "active":
                            break
                        await asyncio.sleep(0.02)
                crash_cursor = (await client.get("/tasks/events")).json()["latest"]
                first.kill()
                assert await asyncio.wait_for(first.wait(), 5) == -signal.SIGKILL
                try:
                    await pending
                except httpx.TransportError:
                    pass
                else:
                    raise AssertionError("an in-flight request returned after SIGKILL")
            finally:
                if first.returncode is None:
                    first.kill()
                    await first.wait()

            recovered = await start()
            try:
                await wait_ready(client)
                assert (await client.get("/tasks/completed")).json()["status"] == "completed"
                assert (await client.get("/tasks/active")).json()["status"] == "interrupted"
                async with client.stream("GET", "/events", headers={"last-event-id": str(crash_cursor)}) as response:
                    assert response.status_code == 200
                    fields = {}
                    async for line in response.aiter_lines():
                        if not line:
                            break
                        key, value = line.split(":", 1)
                        fields[key] = value.strip()
                    assert fields["event"] == "task" and int(fields["id"]) == crash_cursor + 1
                    assert json.loads(fields["data"])["status"] == "interrupted"
                page = (await client.get("/tasks/events?limit=2")).json()
                assert len(page["events"]) == 2 and page["next"] == page["events"][-1]["sequence"]
                next_page = (await client.get(f"/tasks/events?after={page['next']}&limit=2")).json()
                assert next_page["events"][0]["sequence"] == page["next"] + 1
                assert (await submit("after-restart")).status_code == 200
                cli = await asyncio.create_subprocess_exec("./hir", "status", "after-restart",
                    "--port", "18394", stdout=asyncio.subprocess.PIPE)
                cli_output, _ = await asyncio.wait_for(cli.communicate(), 5)
                assert cli.returncode == 0 and json.loads(cli_output)["status"] == "completed"
                assert journal.stat().st_mode & 0o777 == 0o600
                backup, restored = root / "backup.sqlite3", root / "restored.sqlite3"
                snapshot(journal, backup)
                snapshot(backup, restored)
                with closing(open_readonly(restored)) as db:
                    verify(db)
                    assert export_events(db, crash_cursor, 1)[0]["status"] == "interrupted"
                invalid = root / "invalid.sqlite3"
                invalid.write_bytes(b"invalid database fixture")
                try:
                    snapshot(invalid, root / "must-not-exist.sqlite3")
                except sqlite3.DatabaseError:
                    pass
                else:
                    raise AssertionError("corrupt snapshot accepted")
                assert not (root / "must-not-exist.sqlite3").exists()
                print(json.dumps({"elapsed_ms": round((time.perf_counter() - started) * 1000, 2),
                    "competing_gateway_rejected": True, "hard_kill": True, "backend_port_reclaimed": True,
                    "completed_survived": True, "interrupted_recovered": True, "sse_replay_id": int(fields["id"]),
                    "redacted_config":True, "cursor_pagination": True, "cli_status": True, "online_backup_restore": True, "corruption_rejected": True, "host_and_origin_rejected": True, "journal_mode": "0600"}))
            finally:
                if recovered.returncode is None:
                    recovered.send_signal(signal.SIGTERM)
                    assert await asyncio.wait_for(recovered.wait(), 5) == 0


if __name__ == "__main__":
    asyncio.run(main())
