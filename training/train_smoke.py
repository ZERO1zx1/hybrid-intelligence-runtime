"""Three-step CPU adapter smoke test with frozen base and assistant-only supervision."""
import copy
import hashlib
import json
import math
import resource
import time
from pathlib import Path

import torch
from peft import LoraConfig, get_peft_model, set_peft_model_state_dict
from safetensors.torch import load_file
from transformers import AutoModelForCausalLM, AutoTokenizer

BASE=Path("weights")
STEPS=3
LIMIT_KIB=int(8.5*1024**2)
MIN_AVAILABLE_KIB=700*1024

def monitor():
    peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    with open("/proc/meminfo") as stream:
        available=int(next(line.split()[1] for line in stream if line.startswith("MemAvailable:")))
    if peak>LIMIT_KIB or available<MIN_AVAILABLE_KIB:
        raise RuntimeError(f"memory gate peak_kib={peak} available_kib={available}")
    return peak,available

def fingerprint(path):
    sha=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):
            sha.update(chunk)
    return sha.hexdigest()

def main():
    torch.manual_seed(20261127)
    torch.set_num_threads(6)
    torch.set_num_interop_threads(1)
    manifest=json.loads(Path("provenance.json").read_text())
    assert manifest["license"]=="CC-BY-4.0"
    assert fingerprint(Path("train.jsonl"))==manifest["generated"]["train"]["sha256"]
    assert fingerprint(Path("dev.jsonl"))==manifest["generated"]["dev"]["sha256"]
    if Path("adapter").exists() or Path("adapter.partial").exists():
        raise ValueError("adapter output already exists")
    monitor()
    start=time.monotonic()
    tokenizer=AutoTokenizer.from_pretrained(BASE,local_files_only=True)
    base=AutoModelForCausalLM.from_pretrained(BASE,dtype=torch.bfloat16,local_files_only=True,
                                             low_cpu_mem_usage=True,attn_implementation="sdpa")
    base.config.use_cache=False
    adapter=get_peft_model(base,LoraConfig(r=4,lora_alpha=8,target_modules=["q_proj","v_proj"],
                                          task_type="CAUSAL_LM",lora_dropout=0))
    adapter.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant":False})
    trainable={name:p for name,p in adapter.named_parameters() if p.requires_grad}
    assert trainable and all("lora_" in name for name in trainable)
    before={name:p.detach().clone() for name,p in trainable.items()}
    optimizer=torch.optim.AdamW(trainable.values(),lr=2e-4)
    print(json.dumps(dict(event="loaded",seconds=time.monotonic()-start,adapter_params=sum(p.numel() for p in trainable.values()),
                          base_dtype=str(next(base.parameters()).dtype),memory_kib=monitor())),flush=True)

    def encode(record):
        prefix=tokenizer.apply_chat_template([{"role":"user","content":record["text"]}],
                                              tokenize=True,add_generation_prompt=True,enable_thinking=False)
        target=tokenizer(record["category"],add_special_tokens=False)["input_ids"]
        target.append(tokenizer.eos_token_id)
        if len(prefix)+len(target)>256:
            raise ValueError("fixture exceeds declared sequence budget")
        return torch.tensor([prefix+target]),torch.tensor([[-100]*len(prefix)+target])

    adapter.train()
    with open("train.jsonl") as train:
        for step in range(1,STEPS+1):
            row=json.loads(next(train))
            x,y=encode(row)
            start=time.monotonic()
            optimizer.zero_grad(set_to_none=True)
            loss=adapter(input_ids=x,labels=y).loss
            assert math.isfinite(loss.item())
            loss.backward()
            assert all(p.grad is None or bool(torch.isfinite(p.grad).all()) for p in trainable.values())
            optimizer.step()
            delta=sum(int(torch.count_nonzero(p.detach()!=before[n])) for n,p in trainable.items())
            peak,available=monitor()
            print(json.dumps(dict(event="optimizer_step",step=step,loss=loss.item(),seconds=time.monotonic()-start,
                changed_elements=delta,sequence_tokens=x.shape[1],supervised_tokens=int((y!=-100).sum()),
                example_normalized_sha256=row["normalized_sha256"],peak_rss_kib=peak,min_available_sample_kib=available)),flush=True)
    if not delta:
        raise RuntimeError("adapter weights did not change")
    adapter.eval()
    with open("dev.jsonl") as stream:
        x,_=encode(json.loads(next(stream)))
    with torch.inference_mode():
        before_reload=adapter(input_ids=x).logits[0,-1].float()
    adapter.save_pretrained("adapter.partial",safe_serialization=True)
    adapter.add_adapter("reload", copy.deepcopy(adapter.peft_config["default"]))
    params=dict(adapter.named_parameters())
    for name,p in trainable.items():
        target=params[name.replace(".default.",".reload.")]
        target.data=target.data.to(p.dtype)
    saved=load_file("adapter.partial/adapter_model.safetensors",device="cpu")
    for name,p in trainable.items():
        assert torch.equal(saved[name.replace(".default.",".")],p.detach()), name
    set_peft_model_state_dict(adapter,saved,adapter_name="reload")
    adapter.set_adapter("reload")
    adapter.eval()
    params=dict(adapter.named_parameters())
    reload_delta=max(float((p.detach().float()-params[name.replace(".default.",".reload.")].detach().float()).abs().max()) for name,p in trainable.items())
    if reload_delta != 0:
        raise RuntimeError(f"checkpoint tensor mismatch: {reload_delta}")
    with torch.inference_mode():
        after_reload=adapter(input_ids=x).logits[0,-1].float()
    logit_delta=float((before_reload-after_reload).abs().max())
    equal=torch.equal(before_reload,after_reload)
    same_argmax=int(before_reload.argmax())==int(after_reload.argmax())
    print(json.dumps(dict(event="reload_comparison",parameter_delta=reload_delta,logit_delta=logit_delta,
                          bitwise_equal=equal,argmax_equal=same_argmax)),flush=True)
    assert same_argmax and torch.allclose(before_reload,after_reload,atol=0.02,rtol=0.002)
    Path("adapter.partial").rename("adapter")
    print(json.dumps(dict(event="verified_checkpoint",changed_elements=delta,reload_max_abs_delta=logit_delta,
        adapter_sha256=fingerprint(Path("adapter/adapter_model.safetensors")),memory_kib=monitor())),flush=True)

if __name__=="__main__":
    main()
