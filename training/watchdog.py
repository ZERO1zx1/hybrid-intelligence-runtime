"""Bound smoke training without changing executor policy or cgroups."""
import json
import re
import subprocess
import sys
import time
from pathlib import Path

start=time.monotonic()
peak=0
available_low=None
with open("training.jsonl","w",buffering=1) as out,open("training.stderr","w",buffering=1) as err:
    with subprocess.Popen([sys.executable,"train_smoke.py"],stdout=out,stderr=err) as process:
        reason=None
        while process.poll() is None:
            try:
                rss=int(re.search(r"VmHWM:\s+(\d+)",Path(f"/proc/{process.pid}/status").read_text())[1])
                available=int(re.search(r"MemAvailable:\s+(\d+)",Path("/proc/meminfo").read_text())[1])
                peak=max(peak,rss)
                available_low=min(available_low or available,available)
            except (FileNotFoundError,TypeError):
                continue
            if peak>int(8.5*1024**2) or available<700*1024 or time.monotonic()-start>300:
                reason="resource ceiling exceeded"
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                break
            time.sleep(.25)
        status=process.wait()
print(json.dumps(dict(exit_code=status,stop_reason=reason,observed_peak_rss_kib=peak,
                      lowest_available_kib=available_low,elapsed_seconds=time.monotonic()-start)))
raise SystemExit(status)
