"""Run the two GGUF parity arms sequentially against a pinned local server."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import time

import httpx

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("server", type=Path)
    parser.add_argument("model", type=Path)
    args = parser.parse_args()
    endpoint = "http://127.0.0.1:18395"
    with httpx.Client(base_url=endpoint, timeout=1, trust_env=False) as client:
        for arm in ("gguf-base", "gguf-adapter"):
            command = [str(args.server.resolve()), "-m", str(args.model.resolve()), "-ngl", "0", "-c", "2048",
                       "-t", "6", "-tb", "6", "-np", "1", "--host", "127.0.0.1", "--port", "18395",
                       "--jinja", "--no-cache-prompt"]
            if arm == "gguf-adapter":
                command.extend(["--lora", str(ROOT / "training/adapter.gguf")])
            with (ROOT / "reports" / f"hir-continuation-parity-{arm}.log").open("w") as log:
                with subprocess.Popen(command, stdout=log, stderr=log,
                                      env={k: v for k, v in os.environ.items() if k != "LLAMA_API_KEY"}) as inference:
                    try:
                        deadline = time.monotonic() + 30
                        while time.monotonic() < deadline:
                            if inference.poll() is not None:
                                raise RuntimeError(f"{arm} inference exited before readiness")
                            try:
                                if client.get("/health").is_success:
                                    break
                            except httpx.TransportError:
                                pass
                            time.sleep(0.1)
                        else:
                            raise TimeoutError(f"{arm} readiness deadline")
                        subprocess.run([sys.executable, str(ROOT / "training/parity_matrix.py"),
                                        "gguf", endpoint, arm], check=True, timeout=240)
                    finally:
                        if inference.poll() is None:
                            inference.terminate()
                            try:
                                inference.wait(timeout=8)
                            except subprocess.TimeoutExpired:
                                inference.kill()
                                inference.wait(timeout=5)


if __name__ == "__main__":
    main()
