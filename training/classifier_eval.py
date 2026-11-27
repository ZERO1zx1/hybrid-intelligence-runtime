"""Offline classification experiment using publisher data only."""
import collections
import hashlib
import json
import math
import re
import sqlite3
import statistics
import sys
import time
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline

source=Path(sys.argv[1])
manifest=json.loads((source/"provenance.json").read_text())
assert manifest["license"]=="CC-BY-4.0"
parts={}
for split in ("train","dev","test"):
    blob=(source/f"{split}.jsonl").read_bytes()
    assert hashlib.sha256(blob).hexdigest()==manifest["generated"][split]["sha256"]
    parts[split]=[json.loads(line) for line in blob.splitlines()]
sets=[{r["normalized_sha256"] for r in p} for p in parts.values()]
assert not any(a&b for i,a in enumerate(sets) for b in sets[i+1:])
train,dev,test=parts["train"],parts["dev"],parts["test"][50:]
def tokens(text):
    return set(re.findall(r"[a-z0-9]+",text.lower()))

begin=time.perf_counter()
docs=[tokens(r["text"]) for r in train]
index=collections.defaultdict(list)
for i,terms in enumerate(docs):
    for t in terms:
        index[t].append(i)
jaccard_build=time.perf_counter()-begin
begin=time.perf_counter()
db=sqlite3.connect(":memory:")
db.execute("CREATE VIRTUAL TABLE corpus USING fts5(text, label UNINDEXED, source UNINDEXED)")
db.executemany("INSERT INTO corpus VALUES(?,?,?)",[(r["text"],r["category"],r["normalized_sha256"]) for r in train])
fts_build=time.perf_counter()-begin
def jaccard(text):
    terms=tokens(text)
    overlap=collections.Counter(i for t in terms for i in index.get(t,()))
    best=sorted(overlap,key=lambda i:(-overlap[i]/len(terms|docs[i]),i))[:3]
    return [(train[i]["category"],train[i]["normalized_sha256"]) for i in best]
def fts(text):
    terms=sorted(tokens(text))
    if not terms:
        return []
    return db.execute("SELECT label,source FROM corpus WHERE corpus MATCH ? ORDER BY rank,rowid LIMIT 3",
                     (" OR ".join('"' + t + '"' for t in terms),)).fetchall()
def wilson_lower(k,n):
    if not n:
        return 0
    p=k/n
    z=1.96
    return (p+z*z/(2*n)-z*math.sqrt((p*(1-p)+z*z/(4*n))/n))/(1+z*z/n)
def run_retrieval(method,rows):
    results=[]
    for row in rows:
        start=time.perf_counter_ns()
        found=method(row["text"])
        results.append(dict(id=row["normalized_sha256"],expected=row["category"],found=found,
                            ms=(time.perf_counter_ns()-start)/1e6))
    return results
def report(results):
    n=len(results)
    hits=sum(bool(r["found"]) and r["found"][0][0]==r["expected"] for r in results)
    return dict(n=n,correct=hits,accuracy=hits/n,wilson_95_lower=wilson_lower(hits,n),
      hit_at_3=sum(any(l==r["expected"] for l,_ in r["found"]) for r in results)/n,
      category_precision_at_3=sum(sum(l==r["expected"] for l,_ in r["found"])/3 for r in results)/n,
      median_ms=statistics.median(r["ms"] for r in results))
x=[r["text"] for r in train]
y=[r["category"] for r in train]
dev_x=[r["text"] for r in dev]
dev_y=np.asarray([r["category"] for r in dev])
candidates=[]
for analyzer,ngram,c in (("word",(1,2),4),("char_wb",(3,5),4)):
    start=time.perf_counter()
    model=make_pipeline(TfidfVectorizer(analyzer=analyzer,ngram_range=ngram,min_df=2,max_features=40000),
                        LogisticRegression(C=c,max_iter=200,random_state=0))
    model.fit(x,y)
    elapsed=time.perf_counter()-start
    probs=model.predict_proba(dev_x)
    cls=model.classes_[probs.argmax(axis=1)]
    candidates.append((float(np.mean(cls==dev_y)),model,probs,elapsed,analyzer,ngram))
dev_acc,model,probs,fit_seconds,analyzer,ngram=max(candidates,key=lambda c:c[0])
dev_conf=probs.max(axis=1)
dev_correct=model.classes_[probs.argmax(axis=1)]==dev_y
eligible=[]
for t in np.arange(.40,1,.025):
    keep=dev_conf>=t
    if keep.mean()>=.25 and wilson_lower(int(np.sum(keep&dev_correct)),int(keep.sum()))>=.95:
        eligible.append(float(t))
threshold=min(eligible,default=None)
if "--export" in sys.argv:
    vectorizer, logistic = model.steps[0][1], model.steps[1][1]
    vocabulary = sorted(vectorizer.vocabulary_, key=vectorizer.vocabulary_.get)
    output=Path(sys.argv[sys.argv.index("--export")+1])
    with output.open("xb") as f:
        np.savez_compressed(f, vocabulary=np.asarray(vocabulary), idf=vectorizer.idf_,
            classes=logistic.classes_.astype(str), weights=logistic.coef_, bias=logistic.intercept_,
            analyzer=np.asarray(analyzer), ngram=np.asarray(ngram),
            threshold=np.asarray(threshold if threshold is not None else 1.1))
start=time.perf_counter()
out=[]
for r in test:
    tic=time.perf_counter_ns()
    p=model.predict_proba([r["text"]])[0]
    i=int(p.argmax())
    out.append(dict(id=r["normalized_sha256"],answer=str(model.classes_[i]),expected=r["category"],
                    score=float(p[i]),ms=(time.perf_counter_ns()-tic)/1e6))
selected=[r for r in out if threshold is not None and r["score"]>=threshold]
correct=sum(r["answer"]==r["expected"] for r in out)
select_correct=sum(r["answer"]==r["expected"] for r in selected)
raw={name:run_retrieval(method,test) for name,method in (("jaccard",jaccard),("fts5_bm25",fts))}
summary={name:report(result) for name,result in raw.items()}
summary.update({"classifier":{"correct":correct,"n":len(out),"accuracy":correct/len(out),
    "median_ms":statistics.median(r["ms"] for r in out),"fit_seconds":fit_seconds,"dev_accuracy":dev_acc,
    "analyzer":analyzer,"ngram":ngram,"threshold":threshold,"selective_coverage":len(selected)/len(out),
    "selective_correct":select_correct,"selective_n":len(selected),
    "selective_wilson_95_lower":wilson_lower(select_correct,len(selected))},
    "train_class_min":min(collections.Counter(y).values()),"train_class_max":max(collections.Counter(y).values()),
    "build_seconds":{"jaccard":jaccard_build,"fts5_bm25":fts_build},
    "fts5_bytes":db.execute("PRAGMA page_count").fetchone()[0]*db.execute("PRAGMA page_size").fetchone()[0]})
Path("reports/retrieval-classifier-raw.json").write_text(json.dumps(dict(raw,classifier=out)))
Path("reports/retrieval-classifier.json").write_text(json.dumps(summary,indent=2))
print(json.dumps(summary,indent=2))
