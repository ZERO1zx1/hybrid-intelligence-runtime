"""Report README coverage of maintained directories and relative link validity."""
import json
import os
import re
from pathlib import Path, PurePosixPath

ROOT=Path(__file__).resolve().parents[1]
reasons={"target":"compiled build","__pycache__":"Python generated"," .venv":"virtual environment",
         ".venv":"virtual environment",".pytest_cache":"test cache",".git":"Git internals",
         "training/weights":"vendored model artifacts","training/bank77":"third-party dataset files",
         "training/adapter":"generated checkpoint","reports/training-recheck/adapter":"generated checkpoint",
         "reports/training-recheck/weights":"model link"}

def main():
    directories, excluded, missing, broken = [],[],[],[]
    for parent, children, _ in os.walk(ROOT):
        root=Path(parent)
        for name in children[:]:
            path=root/name
            rel=path.relative_to(ROOT).as_posix()
            reason=reasons.get(rel) or reasons.get(name)
            if name.startswith(".v102-"):
                reason="runtime SQLite/cache"
            if reason or path.is_symlink():
                children.remove(name)
                excluded.append({"path":rel,"reason":reason or "symlink"})
        directories.append(root.relative_to(ROOT).as_posix())
        readme=root/"README.md"
        if not readme.is_file() or len(readme.read_text().split())<18:
            missing.append(str(readme.relative_to(ROOT)))
            continue
        for link in re.findall(r"\]\(([^\s)]+)\)",readme.read_text()):
            target=link.split("#",1)[0]
            if not target or ":" in target:
                continue
            if PurePosixPath(target).is_absolute() or not (root/target).exists():
                broken.append({"file":str(readme.relative_to(ROOT)),"target":target})
    report={"maintained":len(directories),"covered":len(directories)-len(missing),
            "excluded":sorted(excluded,key=lambda d:d["path"]),"missing":missing,"broken_links":broken,
            "status":"PASS" if not missing and not broken else "FAIL"}
    print(json.dumps(report,indent=2))
    raise SystemExit(bool(missing or broken))

if __name__=="__main__":
    main()
