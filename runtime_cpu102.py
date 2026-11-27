"""Measure process-tree CPU and maximum child RSS for a deterministic MCP run."""
import json
import os
import resource
import subprocess
import sys
import tempfile
import time
from pathlib import Path

with tempfile.TemporaryDirectory(prefix=".v102-eval-",dir=".") as state:
    began=time.monotonic()
    subprocess.run([sys.executable,"evaluate102.py","--deterministic-only"],
                   env={**os.environ,"V102_STATE":Path(state).name},
                   stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True)
    r=resource.getrusage(resource.RUSAGE_CHILDREN)
    print(json.dumps(dict(elapsed_seconds=time.monotonic()-began,child_user_cpu_seconds=r.ru_utime,
        child_system_cpu_seconds=r.ru_stime,maximum_child_rss_kib=r.ru_maxrss,
        workload="210 direct computations and 630 deterministic MCP calls",
        note="maximum individual child RSS, not process tree aggregate"),indent=2))
