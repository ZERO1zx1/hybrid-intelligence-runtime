"""Create audited deterministic splits; preserve publisher utterances and labels."""
import csv
import datetime
import hashlib
import json
import unicodedata
from pathlib import Path

ROOT=Path(__file__).resolve().parent
BANK=ROOT/"bank77"
REV="57ec275d8078af65b7731c2a98be812d844a6d6b"
SOURCE="https://github.com/PolyAI-LDN/task-specific-datasets"
BASE_REV="70d244cc86ccca08cf5af4e1e306ecf908b1ad5e"

def digest(b):
    return hashlib.sha256(b).hexdigest()

def normalized(text):
    return " ".join(unicodedata.normalize("NFKC",text).casefold().split())

def make():
    license_path=BANK/"LICENSE"
    if not license_path.read_text().startswith("Attribution 4.0 International"):
        raise ValueError("publisher license unavailable or unexpected")
    labels=set(json.loads((BANK/"categories.json").read_text()))
    data={"train":[],"dev":[],"test":[]}
    split_hashes={k:set() for k in data}
    duplicate_hashes=set()
    seen=set()
    for source in ("test","train"):
        with (BANK/f"{source}.csv").open(newline="",encoding="utf-8") as stream:
            for row in csv.DictReader(stream):
                text,category=row["text"],row["category"]
                if not text.strip() or category not in labels:
                    raise ValueError("invalid publisher row")
                normal=digest(normalized(text).encode())
                if normal in seen:
                    duplicate_hashes.add(normal)
                    continue
                seen.add(normal)
                split="test" if source=="test" else ("dev" if int(normal,16)%10==0 else "train")
                split_hashes[split].add(normal)
                data[split].append(dict(text=text,category=category,
                    exact_sha256=digest(text.encode()),normalized_sha256=normal))
    for a,b in (("test","train"),("test","dev"),("train","dev")):
        assert not split_hashes[a]&split_hashes[b]
        assert not {r["exact_sha256"] for r in data[a]}&{r["exact_sha256"] for r in data[b]}
    generated={}
    for name,rows in data.items():
        rows.sort(key=lambda x:x["normalized_sha256"])
        path=ROOT/f"{name}.jsonl"
        path.write_text("".join(json.dumps(r,ensure_ascii=False)+"\n" for r in rows))
        generated[name]={"rows":len(rows),"sha256":digest(path.read_bytes())}
    manifest=dict(source=SOURCE,revision=REV,license="CC-BY-4.0",
        attribution="PolyAI, BANKING77 (Casanueva et al., 2020). Preserve license and identify deterministic split/deduplication changes.",
        acquired_utc=datetime.datetime.now(datetime.timezone.utc).date().isoformat(),
        provenance="Publisher-provided expert-authored utterances and intent labels",
        allowed_use="Offline research on informational intent classification; no financial action",
        transformations="Mechanical normalization and hash deduplication; publisher text and category bytes unchanged",
        split="Official test has priority. Publisher train rows split by normalized SHA-256 modulo 10, with residue 0 assigned to dev. Each split sorted by hash.",
        removed_duplicate_normalized_sha256=sorted(duplicate_hashes),files={
        name:digest((BANK/name).read_bytes()) for name in ("train.csv","test.csv","categories.json","LICENSE")},
        generated=generated,base_model=dict(repository="Qwen/Qwen3-1.7B",revision=BASE_REV,license="Apache-2.0"))
    (ROOT/"provenance.json").write_text(json.dumps(manifest,indent=2)+"\n")
    print(json.dumps(generated))

if __name__=="__main__":
    make()
