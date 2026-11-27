"""Compare original PEFT deployment to GGUF on matching held-out examples."""
import json
import time

import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

from eval_spec import MAX_TOKENS, SYSTEM, label, prompt, rows, taxonomy

def main():
    torch.set_num_threads(6)
    torch.set_num_interop_threads(1)
    tokenizer=AutoTokenizer.from_pretrained("weights",local_files_only=True)
    base=AutoModelForCausalLM.from_pretrained("weights",local_files_only=True,dtype=torch.bfloat16,
                                             low_cpu_mem_usage=True,attn_implementation="sdpa")
    model=PeftModel.from_pretrained(base,"adapter",is_trainable=False).eval()
    valid=set(taxonomy())
    for row in rows("test")[:10]:
        messages=[{"role":"system","content":SYSTEM},{"role":"user","content":prompt(row["text"])}]
        ids=tokenizer.apply_chat_template(messages,tokenize=True,add_generation_prompt=True,enable_thinking=False,
                                           return_tensors="pt")
        start=time.perf_counter()
        with torch.inference_mode():
            output=model.generate(ids,attention_mask=torch.ones_like(ids),max_new_tokens=MAX_TOKENS,
                                  do_sample=False,pad_token_id=tokenizer.eos_token_id)
        answer=label(tokenizer.decode(output[0,ids.shape[-1]:],skip_special_tokens=True))
        print(json.dumps(dict(id=row["normalized_sha256"],answer=answer,expected=row["category"],
                              correct=answer==row["category"],valid=answer in valid,
                              latency_ms=(time.perf_counter()-start)*1000)),flush=True)

if __name__=="__main__":
    main()
