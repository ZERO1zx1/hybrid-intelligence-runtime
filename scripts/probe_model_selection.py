"""Verify real pinned-model selection, refusal, and rollback across gateway starts."""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import signal
import subprocess
import tempfile
import time

import httpx


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine", type=Path)
    parser.add_argument("small", type=Path)
    parser.add_argument("large", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        folder = Path(directory)
        env = {**os.environ, "HIR_MODEL_DATABASE": str(folder / "models.sqlite3")}

        def select(*flags, check=True):
            result = subprocess.run(["./hir", "model", *map(str, flags)], env=env,
                                    capture_output=True, text=True, timeout=20, check=check)
            return json.loads(result.stdout) if check else result

        @contextmanager
        def serve():
            with subprocess.Popen(["./hir", "serve", "--binary", str(args.engine.resolve()),
                                   "--port", "18398", "--backend-port", "18399", "--context", "1024",
                                   "--task-journal", str(folder / "gateway.sqlite3")], env=env,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as process:
                try:
                    yield process
                finally:
                    if process.poll() is None:
                        process.send_signal(signal.SIGTERM)
                        try:
                            assert process.wait(timeout=8) == 0
                        except subprocess.TimeoutExpired:
                            process.kill()
                            process.wait(timeout=5)
                            raise

        def observed_name():
            with serve() as process, httpx.Client(base_url="http://127.0.0.1:18398",
                                                  trust_env=False, timeout=1) as client:
                deadline = time.monotonic() + 20
                while time.monotonic() < deadline:
                    if process.poll() is not None:
                        raise RuntimeError("selected gateway exited")
                    try:
                        if client.get("/ready").is_success:
                            catalog = client.get("/models").json()
                            assert catalog["configured_model_provenance_verified"]
                            assert not catalog["automatic_adapter_activation"]
                            return catalog["configured_model"]
                    except httpx.TransportError:
                        pass
                    time.sleep(0.05)
                raise TimeoutError("gateway readiness timeout")

        assert select("status") == {"selected": None, "previous": None}
        assert select("rollback", check=False).returncode == 2
        bad = folder / args.small.name
        bad.write_bytes(b"damaged fixture")
        assert select("activate", bad, check=False).returncode == 2
        assert select("activate", args.small)["selected"] == str(args.small.resolve())
        assert select("activate", args.large)["previous"] == str(args.small.resolve())
        before = observed_name()
        assert before == args.large.name
        assert select("rollback")["selected"] == str(args.small.resolve())
        after = observed_name()
        assert after == args.small.name
        print(json.dumps({"corrupted_model_rejected": True, "rollback_without_history_rejected": True,
                          "initial_gateway_model": before, "rollback_gateway_model": after,
                          "production_adapter_disabled": True, "selection_persisted_across_processes": True}))


if __name__ == "__main__":
    main()
