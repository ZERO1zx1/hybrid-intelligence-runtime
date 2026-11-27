# Decisions

- Preserve the deterministic V10.2 routing and use the V11 Rust LoRA option only for verified experiments.
- Treat missing sections as blocked requirements. Keep the historical experiment archives intact.
- Compare a discriminative classifier against retrieval because the failed three-step LoRA smoke and quantized parity results do not isolate a training-quality cause.
- Recovered the missing V10.1 dataset module instead of replacing the adaptive tests.
- SQLite connection setup now separates journal-mode initialization from routine reads and uses bounded retry during concurrent first use.
- Rust rejects implicit adapter activation; managed process restart is bounded, and SIGTERM reaps the owned inference child.
- Character n-gram TF-IDF logistic regression was selected on dev. Its held-out accuracy beat both lexical baselines. Keep it offline until a dedicated domain and deployment review.
- Default remains deterministic execution, source-addressed document retrieval, or a primary-agent handoff. The Qwen weights, rejected adapter, and classifier are never activated by an operational request.

- Replace the immediate-rejection inference semaphore with a small in-memory priority dispatcher. Preserve one active forwarding request, configurable bounded waiting and the previous rejection behavior via `--max-waiting 0`. Use the request's single deadline and return HTTP overload/cancellation signals without persisting prompt bodies.

- Accept the attached verified 13-section completion plan as authoritative. Retain the original partial report and crosswalk its IDs by subsystem.
- Keep the inherited Rust/Python topology. Add bounded SSE snapshots and local receipt lifecycle without introducing another server, DB engine or model stack.
- Keep classifier weights out of public distribution and require explicit, checksum-pinned advisory use. Preserve rejected LoRA in the historical experiment package only.
