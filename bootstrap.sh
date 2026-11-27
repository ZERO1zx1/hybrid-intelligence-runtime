#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
python3 -m venv .venv
.venv/bin/pip install -r requirements.lock
cargo build --locked
revision=a07831a0081f00077b3cf676514c45e34167126c
if [[ ! -d llama.cpp/.git ]]; then
  git init llama.cpp
  git -C llama.cpp remote add origin https://github.com/ggml-org/llama.cpp.git
fi
git -C llama.cpp fetch --depth 1 origin "$revision"
git -C llama.cpp checkout --detach "$revision"
cmake -S llama.cpp -B llama-build -DCMAKE_BUILD_TYPE=Release -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_EXAMPLES=OFF -DLLAMA_OPENSSL=OFF -DLLAMA_USE_PREBUILT_UI=OFF
cmake --build llama-build -j 4 --target llama-cli llama-server llama-bench
model=Qwen3-4B-Q4_K_M.gguf
checksum=7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5
if [[ ! -f "$model" ]]; then
  curl -fLSs --max-time 600 -o "$model.part" "https://huggingface.co/Qwen/Qwen3-4B-GGUF/resolve/bc640142c66e1fdd12af0bd68f40445458f3869b/$model"
  printf '%s  %s\n' "$checksum" "$model.part" | sha256sum -c -
  mv -- "$model.part" "$model"
fi
printf '%s  %s\n' "$checksum" "$model" | sha256sum -c -
small_model=Qwen3-1.7B-Q4_K_M.gguf
small_checksum=d2387ca2dbfee2ffabce7120d3770dadca0b293052bc2f0e138fdc940d9bc7b5
if [[ ! -f "$small_model" ]]; then
  curl -fLSs --max-time 600 -o "$small_model.part" "https://huggingface.co/ggml-org/Qwen3-1.7B-GGUF/resolve/daeb8e2d528a760970442092f6bf1e55c3b659eb/$small_model"
  printf '%s  %s\n' "$small_checksum" "$small_model.part" | sha256sum -c -
  mv -- "$small_model.part" "$small_model"
fi
printf '%s  %s\n' "$small_checksum" "$small_model" | sha256sum -c -
