import json, os, platform, shutil, subprocess, sys
from pathlib import Path

def command(*args):
    try:
        return subprocess.check_output(args,text=True,stderr=subprocess.DEVNULL,timeout=8).strip()
    except (OSError,subprocess.SubprocessError):
        return None

def snapshot():
    cpu={k.strip():v.strip() for k,v in (line.split(":",1) for line in
         Path("/proc/cpuinfo").read_text().split("\n\n")[0].splitlines() if ":" in line)}
    mem={k:v.strip() for k,v in (l.split(":",1) for l in Path("/proc/meminfo").read_text().splitlines())}
    cg=Path("/sys/fs/cgroup")
    quota={name:(cg/name).read_text().strip() for name in ("cpu.max","memory.max","memory.swap.max") if (cg/name).is_file()}
    paths=[Path("../v10/Qwen3-4B-Q4_K_M.gguf"),Path("../qwen-benchmark/Qwen3-1.7B-Q4_K_M.gguf")]
    return {"os":platform.freedesktop_os_release()["PRETTY_NAME"],"kernel":platform.release(),
      "arch":platform.machine(),"cpu":cpu.get("model name"),"affinity":sorted(os.sched_getaffinity(0)),
      "simd_flags":cpu.get("flags","").split(),"memory":{k:mem[k] for k in ("MemTotal","MemAvailable","SwapTotal")},
      "disk":shutil.disk_usage(".")._asdict(),"gpu_nodes":[str(p) for p in (*Path("/dev").glob("nvidia*"),Path("/dev/kfd"),Path("/dev/dri")) if p.exists()],
      "quota":quota or "UNOBSERVABLE","proc_limits":Path("/proc/self/limits").read_text().splitlines(),
      "workspace_writable":os.access(".",os.W_OK),"python":sys.version.split()[0],
      "cc":command("cc","--version"),"rust":command("rustc","--version"),
      "llama_commit":command("git","-C","../qwen-benchmark/llama.cpp","rev-parse","HEAD"),
      "models":[{"name":p.name,"bytes":p.stat().st_size} for p in paths if p.is_file()],
      "network":{u:command("curl","-sS","--max-time","5","-o","/dev/null","-w","%{http_code}",u)
                 for u in ("https://github.com/ggml-org/llama.cpp","https://huggingface.co/Qwen/Qwen3-1.7B")}}
print(json.dumps(snapshot(),indent=2))
