# Hybrid Intelligence Runtime

A private local Work runtime with verified deterministic tools, source-addressed documentation retrieval, a Rust inference gateway, and reproducible offline training experiments. Current delivery status is **PARTIAL RELEASE**. See FINAL_REPORT_MN.md and ACCEPTANCE_MATRIX.csv.

## Core quick start

Requires Linux, stable Rust/Cargo, Python 3.12, and a C toolchain. Model weights are optional for verified deterministic tools.

```bash
./setup-core.sh
printf '%s\n' '{"id":"local-check","op":"sum","data":{"values":[19,23]}}' |
  .venv/bin/python verified_cli.py
.venv/bin/python project_audit.py
```

The CLI connects to an MCP stdio child. Verified outputs include a content-addressed receipt. Unknown requests are denied or handed back to GPT. Documentation search only reads the fixed repository catalog.

## Local inference experiments

The pinned engine and model artifacts can be prepared using bootstrap.sh. If you already have them, pass their paths directly to the supervisor.

```bash
target/debug/v10-runtime --binary llama-build/bin/llama-server \
  --model Qwen3-1.7B-Q4_K_M.gguf --context 1024
```

The operator can inspect the deployed model and health at http://127.0.0.1:18094/. End the process with Ctrl+C or SIGTERM. The runtime owns its inference child. Production adapter activation is disabled. An offline LoRA experiment requires the explicit experimental flag and local adapter path.

See training/V11.md for the original smoke method and this release's BENCHMARK_REPORT.md for the larger offline classifier study. Training and operational telemetry are separate. No native ChatGPT registration is configured.

### Local request scheduling

The gateway defaults to one active request and eight waiting requests. Set `--max-waiting 0` for immediate overload rejection. Requests may provide `X-Task-Id` and `X-Task-Priority` (0–2, default 1). Higher priorities run first, with FIFO ordering within the same priority. The request deadline includes queue wait. Use `GET /tasks/{id}` to inspect current state and `DELETE /tasks/{id}` to cancel. A successful cancellation returns 202; the waiting HTTP request receives 409. The gateway preserves task status and recent transitions in a local SQLite journal. After a restart it marks unfinished work as interrupted. See the [API contract](docs/API.md) for replay and backup.

## HIR completion package

[Project guide](docs/README.md) maps the maintained paths. The `./hir` entry point retains the verified CLI and Rust supervisor. See [scripts](scripts/README.md) for local receipt administration and [benchmarks](benchmarks/README.md) for the fixed-seed acceptance workload.

HIR Studio serves health, SSE queue and memory snapshots, and a bounded inference form on the loopback gateway. The event stream sends fresh snapshots after reconnect. Live task transitions replay from the bounded durable journal when the browser reconnects with a cursor. Receipt administration is a local CLI separate from the HTTP gateway. The offline Banking77 classifier tool defaults to disabled and returns advisory candidates only when enabled with a pinned checksum. It cannot perform financial actions.
