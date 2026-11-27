#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
mkdir -p weights bank77
model_rev=70d244cc86ccca08cf5af4e1e306ecf908b1ad5e
bank_rev=57ec275d8078af65b7731c2a98be812d844a6d6b
fetch() {
  local source="$1" output="$2"
  if [[ ! -f "$output" ]]; then
    curl -fLsS --max-time 420 "$source" -o "$output.part"
    mv -- "$output.part" "$output"
  fi
}
model_url="https://huggingface.co/Qwen/Qwen3-1.7B/resolve/$model_rev"
data_url="https://raw.githubusercontent.com/PolyAI-LDN/task-specific-datasets/$bank_rev"
for name in config.json generation_config.json tokenizer.json tokenizer_config.json model.safetensors.index.json LICENSE model-00001-of-00002.safetensors model-00002-of-00002.safetensors; do
  fetch "$model_url/$name" "weights/$name"
done
for name in train.csv test.csv categories.json; do
  fetch "$data_url/banking_data/$name" "bank77/$name"
done
fetch "$data_url/LICENSE" bank77/LICENSE
sha256sum -c inputs.sha256
python3 -m venv .venv
.venv/bin/pip install --index-url https://download.pytorch.org/whl/cpu 'torch==2.8.0'
.venv/bin/pip install -r training-requirements.lock
.venv/bin/python provenance.py
