"""Build private source, sanitized publication candidate and evidence tarballs."""
import gzip, hashlib, io, json, re, sys, tarfile
from pathlib import Path, PurePosixPath

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT.parent
CORE="""Cargo.toml Cargo.lock requirements.lock classifier-requirements.lock README.md README.mn.md
PROJECT_MAP.md CONTRIBUTING.md CODE_OF_CONDUCT.md SECURITY.md SUPPORT.md CHANGELOG.md ROADMAP.md
CITATION.cff LICENSE-PROPOSAL.md NOTICE THIRD_PARTY.md hir worker worker.py verified_cli.py verified.py
operations.py classifier_candidate.py adaptive.py dataset.py dashboard.html dashboard_probe.cjs
discover.py setup-core.sh bootstrap.sh evaluate.py evaluate102.py
suite102.py repo102.py resource102.py runtime_cpu102.py summarize102.py
v102-heldout.jsonl v102-repo-fixtures.jsonl v102-failure-analysis.json v102-build.log v102-metrics.json
test_worker.py test_operations.py test_mcp_release.py test_verified.py test_adaptive.py models.json
project_audit.py live_release.py gateway_probe.py queue_probe.py .gitignore
FINAL_REPORT_MN.md KNOWN_LIMITATIONS.md BENCHMARK_REPORT.md SECURITY_AUDIT.md
V10.2.md RESEARCH_SOURCES.md ROOT_CAUSE_ANALYSIS.md RESUME.md
training/V11.md training/parity_matrix.py training/provenance.py training/provenance.json training/bootstrap-v11.sh
training/train_smoke.py training/watchdog.py training/classifier_eval.py training/eval_spec.py
training/eval_gguf.py training/hf_parity.py training/deployment_probe.py training/report_v11.py
training/test_v11.py training/inputs.sha256 training/gate.json training/training-requirements.lock
training/bank77/LICENSE training/weights/LICENSE""".split()
MANAGEMENT="""MASTER_EXECUTION_PROMPT.md MASTER_REQUIREMENTS.json EXECUTION_PLAN.md ACCEPTANCE_MATRIX.csv
PROGRESS.json DECISION_LOG.md EVIDENCE_INDEX.json RESUME_STATE.json RESUME_INSTRUCTIONS.md
EXPERIMENT_HISTORY.json environment_manifest.json""".split()

def subtree(directory, allowed):
    return [str(path.relative_to(ROOT)) for path in (ROOT/directory).rglob("*")
            if path.is_file() and not path.is_symlink()
            and "__pycache__" not in path.parts and allowed(path)]

def package(name, files, public=False):
    archive=OUT/name
    with archive.open("wb") as raw, gzip.GzipFile(fileobj=raw,filename="",mode="wb",mtime=0) as compressed:
        with tarfile.open(fileobj=compressed,mode="w") as tar:
            for relative in sorted(set(files)):
                path=ROOT/relative
                assert path.is_file() and not path.is_symlink()
                data=path.read_bytes()
                if public and relative=="README.md":
                    data=data.replace(b"The complete operating directive is in [directives](directives/README.md). ",b"")
                if public and relative=="PROJECT_MAP.md":
                    data=data.replace(b"[directives](directives/README.md)",b"the private execution plan")
                info=tarfile.TarInfo("hybrid-intelligence-runtime/"+relative)
                info.size=len(data)
                info.mode=0o755 if path.stat().st_mode&0o111 else 0o644
                tar.addfile(info,io.BytesIO(data))
    with tarfile.open(archive) as tar:
        members=tar.getmembers()
        assert all(m.isfile() and ".." not in PurePosixPath(m.name).parts
                   and not PurePosixPath(m.name).is_absolute() for m in members)
        return {"files":len(members),"sha256":hashlib.sha256(archive.read_bytes()).hexdigest()}

def main():
    extra=[item for folder in ("src","scripts","benchmarks","docs",".github") for item in
           subtree(folder,lambda p:p.suffix in (".rs",".py",".cjs",".md",".yml"))]
    readmes=["training/README.md","reports/README.md","artifacts/README.md","evidence/README.md"]
    directives=subtree("directives",lambda p:p.suffix in (".csv",".md") or p.name=="SHA256SUMS")
    public=[item for item in [*CORE,*extra,*readmes] if item!="v102-repo-fixtures.jsonl"]
    veto=re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|\bAKIA[A-Z0-9]{16}\b|\bghp_[A-Za-z0-9]{30,}")
    hits=[name for name in public if veto.search((ROOT/name).read_bytes())]
    assert not hits,"Potential credential-like patterns: "+repr(hits)
    result={}
    result["hir-0.1.0-public-staging.tar.gz"]=package("hir-0.1.0-public-staging.tar.gz",public,True)
    scan={"public_files":len(set(public)),"high_signal_credential_pattern_matches":len(hits),
          "large_weights_and_runtime_db_in_public":False,"scope":"source allowlist and simple patterns, not a vulnerability scan"}
    (ROOT/"reports/hir-release-scan.json").write_text(json.dumps(scan,indent=2)+"\n")
    result["hir-0.1.0-source.tar.gz"]=package("hir-0.1.0-source.tar.gz",[*public,*MANAGEMENT,*directives,"v102-repo-fixtures.jsonl"])
    if "--source-only" not in sys.argv:
        evidence=subtree("reports",lambda p:p.name.startswith(("hir-","studio-","previous-","prior-crosswalk","documentation_","directive-")) or p.parent.name=="hir-content-evidence" or p.name in ("README.md","retrieval-classifier.json","classifier-gate.json"))
        evidence += ["training/v11-metrics.json","training/v11-hf-parity.jsonl","training/v11-deployment.json",
                     "reports/queue-probe.json","reports/model-checks.json","reports/retrieval-classifier-raw.json",
                     "reports/browser-install.log","reports/browser-alternative.log","reports/browser-path.log"]
        refs=set()
        for report in ("reports/hir-work-delegations.jsonl","reports/hir-holdout.jsonl"):
            for line in (ROOT/report).read_text().splitlines():
                row=json.loads(line)
                obj=row.get("actual") or row.get("response")
                if isinstance(obj,dict) and obj.get("evidence"):
                    refs.add(obj["evidence"])
        for digest in sorted(refs):
            location=f"reports/hir-content-evidence/{digest}"
            assert (ROOT/location).is_file(), location
            assert hashlib.sha256((ROOT/location).read_bytes()).hexdigest()==digest
        result["hir-0.1.0-evidence.tar.gz"]=package("hir-0.1.0-evidence.tar.gz",[
           *evidence,*MANAGEMENT,"FINAL_REPORT_MN.md","BENCHMARK_REPORT.md","KNOWN_LIMITATIONS.md",
           "SECURITY_AUDIT.md","RESUME.md","training/provenance.json"])
        report = (ROOT / "FINAL_REPORT_MN.md").read_bytes()
        (OUT / "HIR-FINAL_REPORT_MN.md").write_bytes(report)
        result["HIR-FINAL_REPORT_MN.md"] = {
            "sha256": hashlib.sha256(report).hexdigest()
        }
        matrix = (ROOT / "ACCEPTANCE_MATRIX.csv").read_bytes()
        (OUT / "HIR-ACCEPTANCE_MATRIX.csv").write_bytes(matrix)
        result["HIR-ACCEPTANCE_MATRIX.csv"] = {
            "sha256": hashlib.sha256(matrix).hexdigest()
        }
        (OUT/"HIR-SHA256SUMS").write_text("".join(f"{info['sha256']}  {name}\n" for name,info in result.items()))
    print(json.dumps(result,indent=2))

if __name__=="__main__":
    main()
