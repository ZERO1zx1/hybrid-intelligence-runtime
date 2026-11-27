"""Apply executed evidence to the authoritative 147-row acceptance template."""
import csv, json
from collections import Counter
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
rows=list(csv.DictReader((ROOT/"directives/ACCEPTANCE_MATRIX.csv").open()))
ledger={}
def set_(section, ids, status, evidence, detail, command=""):
    for i in ids:
        ledger[f"HIR-{section:02}-{i:03}"]=(status,evidence,detail,command)

set_(0,(2,3,5,6,7,9,10,11,14),"PASS","reports/directive-verification.txt;PROGRESS.json",
     "Verified directive digest inventory and stage checkpoints; no remote publication.")
set_(0,(8,),"PARTIAL","reports/prior-crosswalk.csv","Historical rows retained and crosswalked by subsystem; individual semantic equivalence not audited.")
set_(1,(1,2),"PASS","reports/hir-input-checks.txt","Actual prior source, evidence and adapter hashes matched; originals retained.")
set_(1,(3,7,8),"PARTIAL","KNOWN_LIMITATIONS.md;ROOT_CAUSE_ANALYSIS.md","Audit covers implementation and reproduced evidence within tested scope.")
set_(1,(4,5,6),"PARTIAL","reports/hir-live.jsonl;reports/retrieval-classifier.json;reports/hir-training.jsonl","Reproduced selected earlier outcomes; remaining historical measurements labeled.")
set_(1,(9,10),"PASS","environment_manifest.json;reports/hir-pytest.log","Observed current environment and retained reused components.","./hir doctor; ./hir test")
set_(2,(1,2,5,6,7,10),"PARTIAL","reports/hir-queue.log;reports/hir-model-cancel.json;reports/hir-live.jsonl",
     "Probed bounded queue, real inference cancellation in one case, restart, HTTP/MCP. Complete state machine, malformed MCP and all catalog functions remain open.")
set_(2,(3,4,8,11),"PASS","reports/hir-holdout-summary.json;reports/hir-work-delegations.jsonl;reports/hir-live.jsonl",
     "Executed deterministic and Work checks, plus one independently supervised model at a time.","./hir benchmark; .venv/bin/python project_audit.py; .venv/bin/python live_release.py")
set_(2,(9,),"PARTIAL","docs/DEPLOYMENT.md","Bootstrap path documented; cross-session behavior and native registration unverified.")
set_(3,(1,2,7,9,11),"PARTIAL","reports/hir-holdout-summary.json;reports/retrieval-classifier.json","Existing deterministic first routes plus experimental classifier; integrated cost-aware routing and full comparison incomplete.")
set_(3,(3,4,6),"PASS","reports/classifier-gate.json;reports/hir-classifier-mcp.json;reports/retrieval-classifier.json",
     "Pinned optional non-pickle artifact, default denial, dev-calibrated threshold and 20 tested parity cases.",".venv/bin/python scripts/classifier_probe.py")
set_(3,(5,),"PARTIAL","reports/hir-classifier-mcp.json;reports/retrieval-classifier.json;reports/hir-classifier-calibration.json","Coverage, selective accuracy, per-class outcomes, ECE and six OOD sentinels measured. Broad OOD and classifier memory not verified.")
set_(3,(8,10,12),"PASS","reports/hir-pytest.log;reports/hir-holdout-summary.json","Verified compact results and fixed source matching with existing deterministic boundary.")
set_(3,(13,),"UNOBSERVABLE","","GPT token/quota measurements unavailable.")
set_(4,(1,),"PARTIAL","reports/hir-pytest.log","Receipt schema v2 migrated. Full training/config/registry entity lifecycle is not implemented.")
set_(4,(2,3,4,5,6),"PASS","reports/hir-pytest.log;scripts/README.md","Snapshot restore, cursor export, retention, migration, interrupted transaction, separation and receipt privacy tested for the receipt store.","./hir test")
set_(5,(1,2,3,4,5,6,7,10,13,15),"PASS","reports/hir-training.jsonl;reports/hir-training-watchdog.json;reports/hir-live.jsonl;training/provenance.json",
     "Real CPU smoke, compliant split, checkpoint digest, candidate denial and rollback.")
set_(5,(8,9,11,12,14,16),"PARTIAL","reports/hir-training.jsonl;training/v11-metrics.json;ROOT_CAUSE_ANALYSIS.md",
     "Reproduced smoke, original agreement evidence retained. Full resume, longer experimental curves, parity isolation and registry state transitions remain open.")
set_(6,(1,2,3,6,7),"PARTIAL","docs/API.md;reports/hir-browser.json;reports/hir-queue.log",
     "Live inference controls, bounded SSE reconnect and supported fields only. Missing labs, broader API and durable events.")
set_(6,(4,5,8,9,10),"PASS","reports/hir-browser.json;reports/studio-desktop.png;reports/studio-mobile.png",
     "Real sandboxed Chromium render, keyboard submission, cancellation and mobile fixture against live gateway.",".venv/bin/python scripts/browser_acceptance.py")
set_(7,(1,3,4,5,6,7),"PARTIAL","SECURITY_AUDIT.md;reports/hir-pytest.log;reports/hir-release-scan.json",
     "Executed specific boundaries and recovery probes; exhaustive threat, vulnerabilities and licensing audits remain open.")
set_(7,(2,),"PASS","reports/hir-live.jsonl","Gateway and backend exercised over loopback only.")
set_(8,(1,4,6,8,9,13),"PARTIAL","EXPERIMENT_HISTORY.json;BENCHMARK_REPORT.md;reports/hir-rust-test.log",
     "Bounded instrumented iterations; no new comparable GPT/RAG full sweep or all lint/property tooling.")
set_(8,(2,3,5,10,11,14),"PASS","reports/retrieval-classifier.json;reports/hir-holdout-summary.json;reports/hir-pytest.log",
     "Preserved baseline, fresh deterministic execution and no promoted generative candidate.")
set_(8,(7,),"PARTIAL","reports/hir-holdout-summary.json;reports/retrieval-classifier.json","300 new synthetic deterministic cases and separate published classification set. No representative multistage/adversarial comparative set.")
set_(8,(12,),"UNOBSERVABLE","","No actual GPT billing, quota or latency telemetry.")
set_(9,(1,4,6,7,9,10,11,12),"PARTIAL","PROJECT_MAP.md;reports/hir-unpacked-test.log;docs/PUBLICATION.md",
     "Local HIR branding, compatible existing source layout and subset of CLI; full catalog and Git history not rebuilt.")
set_(9,(2,3,5,8),"PARTIAL","PROJECT_MAP.md;KNOWN_LIMITATIONS.md","Active product surface renamed where safe; historical binary names retained, no complete name review.")
set_(10,(1,2,3,4,5,6,8,9,10),"PASS","reports/documentation_audit.json","Verified README coverage, no broken links and manual scoped review.",".venv/bin/python scripts/check_documentation.py")
set_(10,(7,),"PARTIAL","reports/documentation_audit.json","Automated coverage and relative links; obsolete identifiers not exhaustively detected.")
set_(11,(1,5,6,7,8),"PARTIAL","docs/PUBLICATION.md;reports/hir-unpacked-test.log;docs/DEPLOYMENT.md",
     "Staged governance and pinned CI; author metadata, authorization and remote CI unverified.")
set_(11,(2,3,4,9,10,11),"PASS","docs/PUBLICATION.md;LICENSE-PROPOSAL.md;reports/hir-release-scan.json",
     "Proposed only, no publication; model-free setup and local Work bootstrap documented.")
set_(12,(1,2,3),"PARTIAL","ACCEPTANCE_MATRIX.csv;reports/hir-release-scan.json;KNOWN_LIMITATIONS.md",
     "Final acceptance review and scoped scans; missing mandatory gates retained.")
set_(12,(4,5,6,7,8,9,11,12,13),"PASS","FINAL_REPORT_MN.md;RESUME.md;reports/hir-release-scan.json",
     "Partial release, experimental models disabled, archives staged with verified checksums.")

for row in rows:
    key=row["requirement_id"]
    if key in ledger:
        row["status"],row["evidence"],row["implementation"],row["test_command"]=ledger[key]
        if row["status"] in ("PARTIAL","UNOBSERVABLE"):
            row["blocker"]=row["implementation"]
    else:
        row["blocker"]="No separate executed evidence for this requirement."
with (ROOT/"ACCEPTANCE_MATRIX.csv").open("w",newline="") as out:
    writer=csv.DictWriter(out,fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
(ROOT/"MASTER_REQUIREMENTS.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2)+"\n")
print(json.dumps(Counter(row["status"] for row in rows),indent=2))
