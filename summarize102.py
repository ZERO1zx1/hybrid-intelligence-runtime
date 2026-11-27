"""Summarize measured results and emit a per-category retention matrix."""
import collections
import json
import statistics
from pathlib import Path

def read(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines()]

def distribution(samples):
    if not samples:
        return None
    return dict(min=min(samples),median=statistics.median(samples),max=max(samples))

held=read("v102-heldout.jsonl")
answers=json.loads(Path("v102-gpt-answers.json").read_text())
gpt={}
for item in held:
    req=item["request"]
    selection=answers[req["op"]]
    gpt[req["id"]]=selection["same"] if isinstance(selection,dict) else selection[int(req["id"][-2:])-1]
earlier=read("v102-raw.jsonl")
raw=read("v102-compact-clean.jsonl")+read("v102-specialists.jsonl")
report={"A":{"tasks":len(held),"completed":sum(v is not None for v in gpt.values()),
             "correct":sum(gpt[x["request"]["id"]]==x["gold"] for x in held),
             "primary_turns_observed":1,"generation_latency_ms":"UNOBSERVABLE",
             "primary_tokens":"UNOBSERVABLE","answer_payload_bytes":Path("v102-gpt-answers.json").stat().st_size,
             "hash_abstentions":sum(v is None for v in gpt.values())}}
gold={x["request"]["id"]:x["gold"] for x in held}
matrix={}
for arm in ("B","C","D","E","F_unique","F_repeat","both_sequential","both_concurrent"):
    rows=[r for r in raw if r.get("arm")==arm and "reply" in r]
    if not rows:
        continue
    model=[r for r in rows if "schema_valid" in r["reply"]]
    route_counts=collections.Counter(r["reply"].get("route",r["reply"]["status"]) for r in rows)
    handoffs=[r for r in rows if r["reply"]["status"] in ("needs_gpt","mcp_error")]
    protocol=[r["response_bytes"] for r in rows]
    report[arm]=dict(tasks=len(rows),correct=sum(r["correct"] for r in rows),mcp_calls=sum(r["mcp_calls"] for r in rows),
      routed=dict(route_counts),retry_count=0,
      silent_errors=sum(r["reply"]["status"]=="verified" and not r["correct"] for r in rows),
      correct_after_handoff_replay=sum(r["correct"] for r in rows)+sum(r["id"] in gpt and gpt[r["id"]]==gold[r["id"]] for r in handoffs),
      handoff_count=len(handoffs),semantic_mismatches=sum(r["reply"]["schema_valid"] and r["reply"].get("answer")!=gold.get(r["id"],r["reply"].get("answer")) for r in model),
      latency_ms=distribution([r["latency_ms"] for r in rows]),total_elapsed_ms=sum(r["latency_ms"] for r in rows),
      response_bytes=distribution(protocol),response_total_bytes=sum(protocol),
      model_latency_ms=distribution([r["latency_ms"] for r in model]),
      verification_ms=distribution([r["reply"]["verification_ms"] for r in model]),
      model_cpu_percent=distribution([100000*r.get("cpu_seconds",0)/r["latency_ms"] for r in model]),
      inference_cpu_seconds=sum(r.get("cpu_seconds",0) for r in model),
      peak_sampled_inference_rss_kib=max(r.get("sampled_rss_kib",0) for r in rows),
      local_input_tokens=sum(r["reply"]["result"]["usage"].get("prompt_tokens",0) for r in model),
      local_output_tokens=sum(r["reply"]["result"]["usage"].get("completion_tokens",0) for r in model),
      reused_prompt_tokens=sum(r["reply"]["result"]["timings"].get("cache_n",0) for r in model))
    if arm in ("C","D"):
        for op in sorted({r["op"] for r in model}):
            sample=[r for r in model if r["op"]==op]
            matrix.setdefault(op,{})[arm]={"verified":sum(r["correct"] for r in sample),"tested":len(sample),
                "schema_valid":sum(r["reply"]["schema_valid"] for r in sample),
                "median_mcp_ms":statistics.median(r["latency_ms"] for r in sample),
                "enabled":False,"reason":"deterministic source verifier already yields the complete exact answer"}
old=[r["response_bytes"] for r in earlier if r.get("arm")=="E"]
report["protocol_comparison"]={"same_suite_old_dual_output_median_bytes":statistics.median(old),
    "compact_structured_only_median_bytes":report["E"]["response_bytes"]["median"]}
report["resource_events"]=[r for r in raw if r.get("event") in ("resident","stopped","both_resident","both_concurrent_wall")]
Path("v102-capabilities.json").write_text(json.dumps(matrix,indent=2)+"\n")
print(json.dumps(report,indent=2))
