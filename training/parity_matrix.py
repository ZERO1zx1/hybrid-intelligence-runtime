"""Compare ten pinned examples in HF base/PEFT and GGUF base/adapter."""
import argparse
import hashlib
import json
import time
from pathlib import Path

from eval_spec import MAX_TOKENS, ROOT, SYSTEM, label, prompt, rows


def inputs():
    for row in rows("test")[:10]:
        yield row, [{"role": "system", "content": SYSTEM},
                    {"role": "user", "content": prompt(row["text"])}]


def describe(row, arm, rendered, tokens, output, elapsed):
    return {"id": row["normalized_sha256"], "expected": row["category"], "arm": arm,
            "prompt_sha256": hashlib.sha256(rendered.encode()).hexdigest(), "token_ids": tokens,
            "answer": label(output), "elapsed_ms": elapsed * 1000}


def hf():
    import torch
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer

    torch.manual_seed(42)
    torch.set_num_threads(6)
    tokenizer = AutoTokenizer.from_pretrained(ROOT / "weights", local_files_only=True)
    model = AutoModelForCausalLM.from_pretrained(
        ROOT / "weights", local_files_only=True, dtype=torch.bfloat16, low_cpu_mem_usage=True,
        attn_implementation="sdpa",
    ).eval()
    for arm in ("hf-base", "hf-adapter"):
        if arm == "hf-adapter":
            model = PeftModel.from_pretrained(model, ROOT / "adapter", is_trainable=False).eval()
        for row, messages in inputs():
            rendered = tokenizer.apply_chat_template(
                messages, tokenize=False, add_generation_prompt=True, enable_thinking=False,
            )
            tokens = tokenizer(rendered, add_special_tokens=False, return_tensors="pt")
            start = time.perf_counter()
            with torch.inference_mode():
                generated = model.generate(**tokens, max_new_tokens=MAX_TOKENS, do_sample=False,
                                           pad_token_id=tokenizer.eos_token_id)
            answer = tokenizer.decode(generated[0, tokens.input_ids.shape[-1]:], skip_special_tokens=True)
            print(json.dumps(describe(row, arm, rendered, tokens.input_ids[0].tolist(),
                                      answer, time.perf_counter() - start)), flush=True)


def gguf(url, arm):
    import httpx

    with httpx.Client(base_url=url, timeout=40, trust_env=False) as client:
        def request(endpoint, payload):
            response = client.post(endpoint, json=payload)
            response.raise_for_status()
            return response.json()

        for row, messages in inputs():
            rendered = request("/apply-template", {
                "messages": messages, "chat_template_kwargs": {"enable_thinking": False},
            })["prompt"]
            tokens = request("/tokenize", {"content": rendered, "add_special": False,
                                           "parse_special": True})["tokens"]
            start = time.perf_counter()
            answer = request("/completion", {"prompt": tokens, "temperature": 0,
                "n_predict": MAX_TOKENS, "seed": 42, "cache_prompt": False})["content"]
            print(json.dumps(describe(row, arm, rendered, tokens, answer,
                                      time.perf_counter() - start)), flush=True)


def compare(paths):
    records = {}
    for path in paths:
        for line in path.read_text().splitlines():
            row = json.loads(line)
            key = (row["id"], row["arm"])
            if key in records:
                raise ValueError(f"duplicate observation {key}")
            records[key] = row
    ids = {row["id"] for row in records.values()}
    arms = ("hf-base", "hf-adapter", "gguf-base", "gguf-adapter")
    if len(ids) != 10 or len(records) != 40:
        raise ValueError("expected exactly ten examples in each of the four configured arms")
    result = {"cases": len(ids), "arms": {}, "comparisons": {}}
    for arm in arms:
        subset = [records[identifier, arm] for identifier in ids]
        result["arms"][arm] = {"correct": sum(row["answer"] == row["expected"] for row in subset)}
    for left, right in (("hf-base", "gguf-base"), ("hf-adapter", "gguf-adapter"),
                        ("hf-base", "hf-adapter"), ("gguf-base", "gguf-adapter")):
        pairs = [(records[identifier, left], records[identifier, right]) for identifier in sorted(ids)]
        result["comparisons"][left + "/" + right] = {
            key: sum(a[key] == b[key] for a, b in pairs)
            for key in ("prompt_sha256", "token_ids", "answer")
        }
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="arm", required=True)
    sub.add_parser("hf")
    server = sub.add_parser("gguf")
    server.add_argument("url")
    server.add_argument("kind", choices=("gguf-base", "gguf-adapter"))
    cross = sub.add_parser("compare")
    cross.add_argument("paths", nargs="+", type=Path)
    args = parser.parse_args()
    if args.arm == "hf":
        hf()
    elif args.arm == "gguf":
        gguf(args.url, args.kind)
    else:
        compare(args.paths)
