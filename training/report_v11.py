"""Summarize gate results without feeding predictions back to training."""
import json
import statistics
from pathlib import Path

def lines(path):
    p=Path(path)
    return [json.loads(l) for l in p.read_text().splitlines()] if p.exists() else []

gate=json.loads(Path("gate.json").read_text())
raw=lines("v11-eval.jsonl")
report={}
for arm in ("retrieval","prompt","rag","adapter"):
    records=[r for r in raw if r["arm"]==arm and "answer" in r]
    report[arm]={"tasks":len(records),"exact_correct":sum(r["correct"] for r in records),
                 "off_taxonomy":sum(not r["valid"] for r in records),
                 "valid_but_wrong":sum(r["valid"] and not r["correct"] for r in records),
                 "median_latency_ms":statistics.median(r["latency_ms"] for r in records) if records else None,
                 "total_latency_ms":sum(r["latency_ms"] for r in records),
                 "total_mcp_calls":0 if arm=="retrieval" else len(records),
                 "median_mcp_response_bytes":statistics.median(r["response_bytes"] for r in records) if records and "response_bytes" in records[0] else None,
                 "local_input_tokens":sum(r.get("usage",{}).get("prompt_tokens",0) for r in records),
                 "local_output_tokens":sum(r.get("usage",{}).get("completion_tokens",0) for r in records)}
if all(v["tasks"]==gate["test_count"] for v in report.values()):
    best=max(("retrieval","prompt","rag"),key=lambda name:report[name]["exact_correct"])
    delta=(report["adapter"]["exact_correct"]-report[best]["exact_correct"])*100/gate["test_count"]
    slower=report["adapter"]["median_latency_ms"]/report["prompt"]["median_latency_ms"]-1
    no_new_invalid=report["adapter"]["off_taxonomy"]<=report["prompt"]["off_taxonomy"]
    report["promotion"]={"best_untrained":best,"gain_percentage_points":delta,
       "relative_median_latency_change":slower,"no_new_off_taxonomy":no_new_invalid,
       "quality_gate_passed":delta>=gate["minimum_exact_accuracy_uplift_percentage_points"] and
          no_new_invalid and slower<=gate["maximum_relative_inference_latency_increase"]}
else:
    report["promotion"]={"quality_gate_passed":False,"reason":"evaluation incomplete"}
peft=lines("v11-hf-parity.jsonl")
if peft:
    gguf={r["id"]:r for r in raw if r["arm"]=="adapter" and "id" in r}
    pairs=[(r,gguf[r["id"]]) for r in peft if r["id"] in gguf]
    report["parity"]={"matched_cases":len(pairs),"exact_agreement":sum(a["answer"]==b["answer"] for a,b in pairs),
                    "peft_correct":sum(a["correct"] for a,b in pairs),"gguf_correct":sum(b["correct"] for a,b in pairs)}
report["primary_model_tokens"]="UNOBSERVABLE"
print(json.dumps(report,indent=2))
