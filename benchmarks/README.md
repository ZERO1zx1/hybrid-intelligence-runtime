# Deterministic acceptance benchmark

`hir_holdout.py` prepares 300 fixed-seed synthetic tasks and calls the real stdio MCP server. Run `./hir benchmark` from the project root after compiling the numeric helper. Expected answers are computed outside the worker. Raw results go under the local reports directory and include task status, latency, and size. This workload does not measure GPT speed or comparative LLM accuracy.
