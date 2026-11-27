"""Explicitly enabled, checksum-verified, offline intent candidate."""
import functools
import hashlib
import os

from verified import STATE

@functools.lru_cache(maxsize=1)
def load(expected):
    import io
    import zipfile
    import numpy as np
    from sklearn.feature_extraction.text import TfidfVectorizer

    path=STATE/"banking-intent.npz"
    with path.open("rb") as source:
        raw=source.read(40_000_001)
    if len(raw)>40_000_000 or hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError("candidate checksum or size mismatch")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        if sum(member.file_size for member in archive.infolist())>64_000_000:
            raise ValueError("candidate expanded size exceeds ceiling")
    with np.load(io.BytesIO(raw),allow_pickle=False) as data:
        vocabulary={str(key):index for index,key in enumerate(data["vocabulary"])}
        v=TfidfVectorizer(vocabulary=vocabulary,analyzer=str(data["analyzer"]),
                          ngram_range=tuple(int(n) for n in data["ngram"]))
        v.idf_=data["idf"]
        return v,data["classes"],data["weights"],data["bias"],float(data["threshold"])

def review(text):
    expected=os.environ.get("HIR_CLASSIFIER_SHA256")
    if not expected or os.environ.get("HIR_EXPERIMENTAL_CLASSIFIER")!="1":
        return {"status":"disabled","reason":"offline candidate requires explicit enablement and checksum"}
    import numpy as np
    vectorizer,labels,weights,bias,threshold=load(expected)
    x=vectorizer.transform([text])
    if x.nnz==0:
        return {"status":"abstained","reason":"no vocabulary overlap"}
    logits=(x@weights.T)[0]+bias
    scores=np.exp(logits-logits.max())
    scores/=scores.sum()
    best=int(scores.argmax())
    if scores[best]<threshold:
        return {"status":"abstained","reason":"score below development threshold"}
    return {"status":"candidate","label":str(labels[best]),"score":float(scores[best]),
            "reason":"offline candidate; independent verification required"}
