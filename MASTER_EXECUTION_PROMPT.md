# HIR completion execution package

Read all 13 numbered directives in order. Verify checksums before execution. Each file ends with its own END_SECTION marker. The combined master prompt is an alternative representation, not additional scope.

- [00_EXECUTION_CONTRACT](00_EXECUTION_CONTRACT.md)
- [01_RECOVERY_AND_AUDIT](01_RECOVERY_AND_AUDIT.md)
- [02_RUNTIME_AND_MCP](02_RUNTIME_AND_MCP.md)
- [03_ROUTING_RETRIEVAL_CLASSIFIER](03_ROUTING_RETRIEVAL_CLASSIFIER.md)
- [04_DATABASE_LIFECYCLE](04_DATABASE_LIFECYCLE.md)
- [05_TRAINING_AND_MODEL_QUALITY](05_TRAINING_AND_MODEL_QUALITY.md)
- [06_API_FRONTEND_REALTIME](06_API_FRONTEND_REALTIME.md)
- [07_SECURITY_RECOVERY](07_SECURITY_RECOVERY.md)
- [08_RESEARCH_REBUILD_BENCHMARK](08_RESEARCH_REBUILD_BENCHMARK.md)
- [09_REPOSITORY_ORGANIZATION](09_REPOSITORY_ORGANIZATION.md)
- [10_DIRECTORY_DOCUMENTATION](10_DIRECTORY_DOCUMENTATION.md)
- [11_OPEN_SOURCE_AND_DEPLOYMENT](11_OPEN_SOURCE_AND_DEPLOYMENT.md)
- [12_FINAL_AUDIT_AND_RELEASE](12_FINAL_AUDIT_AND_RELEASE.md)

END_OF_PACKAGE_INDEX

# 00 EXECUTION CONTRACT

Act as the accountable principal engineer for Hybrid Intelligence Runtime (HIR). Finish the existing project, not another speculative version. Implement, execute, measure, repair, and package. Use up to 24 hours of permitted execution if available; this is a budget, not a guarantee or permission to bypass limits. Read every numbered file in this package before implementation. Verify SHA256SUMS, section inventory and end markers; do not infer missing instructions. Save the directives in the canonical repository. Recover prior requirements and map them to the new acceptance matrix; no silent omissions. Maintain requirement IDs, evidence paths, exact commands, exit codes, decisions, blockers, progress and resumable checkpoints. Statuses: PASS, FAIL, PARTIAL, BLOCKED, UNSUPPORTED, UNOBSERVABLE, NOT_TESTED, NOT_APPLICABLE (justify). PASS requires executed evidence. Never fabricate results. Prioritize safe working core over optional experiments. Do not publish, push, upload private material, spend money or use external training without explicit authorization.

END_SECTION_00_EXECUTION_CONTRACT

# 01 RECOVERY AND AUDIT

Locate actual V11.1 source, evidence, adapters, final report and checksums; recover earlier V10.2/V11 artifacts only as necessary. Verify hashes, extract safely (reject traversal and unsafe links), preserve originals and checkpoint. Audit actual source, tests, dependencies, schemas, paths, unfinished code and previous acceptance matrix. Historical reported results: deterministic 210/210, zero observed silent errors; 35 Work-to-MCP repository checks; isolated Rust rebuild and 16 tests; Qwen 1.7B and 4B inference, bounded restart/shutdown/rollback; reproducible three-step CPU LoRA, rejected adapter. New 3029-example offline classifier: TF-IDF logistic regression 89.93%, BM25 79.20%, Jaccard 74.65%, classifier median 0.40 ms; selective coverage 75.24%, accuracy among accepted 97.32%. These are reported, not independently reproduced. Known gaps: priority queue, upstream cancellation, DB lifecycle, browser rendering and keyboard tests, missing prompt sections 17–35. Audit all other gaps rather than assuming they are complete. Inspect actual environment (CPU affinity, SIMD, RAM, disk, GPU, network, quotas where observable, dependencies); record manifest. Preserve verified Rust/Tokio/Axum, Python/MCP, llama.cpp, SQLite and existing frontend unless evidence justifies replacement.

END_SECTION_01_RECOVERY_AND_AUDIT

# 02 RUNTIME AND MCP

Complete Rust supervisor and Python runtime: bounded priority queue with starvation prevention, concurrency and backpressure, task IDs and explicit state machine, deadlines, upstream cancellation propagated through MCP/client/gateway/inference where supported, queued and running cancellation, process ownership, graceful shutdown, bounded restart/backoff, health/readiness, model residency and resource budgets. Test races, duplicate submissions, cancellation during generation, queue saturation, crash and restart. Preserve deterministic engine and typed tools for arithmetic, rules, JSON/CSV, hashes, workspace search, AST/dependency inspection, logs, SQL and schema validation. Validate workspace boundaries and arguments. MCP: actual initialize, tools/list, tools/call, typed results, errors, malformed requests, timeout, cancellation and restart. Catalog health/models/run/batch/retrieval/extraction/code/log inspection/verify/status/cancel/metrics/benchmark/memory search/registry/approved activation/rollback. Use actual GPT Work execution interface → local MCP client → stdio server → Rust gateway → router → worker → validator → GPT. Perform at least 30 new meaningful delegations where feasible; record actual calls. Native registration and cross-session persistence only if supported and demonstrated; otherwise document bootstrap path. Verify both Qwen models, provenance/revision/license/hash, context/thread settings, structured output, thinking mode, token limits, startup, throughput, RSS, cancellation and recovery. Avoid simultaneous residency unless measured safe.

END_SECTION_02_RUNTIME_AND_MCP

# 03 ROUTING RETRIEVAL CLASSIFIER

Implement deterministic-first routing: valid beneficial cache, deterministic, retrieval/classifier, RAG, approved specialized adapter, base Qwen, GPT handoff, approval or abstention. Record reason, risk, cost, verification and bounded escalation. Do not use self-reported confidence as correctness. Integrate TF-IDF logistic regression as a candidate behind a disabled-by-default feature flag; reproduce offline results with frozen splits and provenance, fit only on train, calibrate threshold on dev, evaluate untouched test. Measure coverage, selective accuracy, confidence calibration, per-class errors, OOD rejection, end-to-end MCP latency, memory and fallback. Use an independently justified threshold before final testing; reject if unsafe or no benefit. Compare BM25/FTS5, Jaccard, TF-IDF, retrieval-only and RAG; embeddings only if justified. Preserve source IDs and spans, defend against retrieval injection. Implement task-specific semantic validation, exact computations, allowed labels, source evidence and constraints. If validator solves task more efficiently, route directly to it. Cache keys include model/config/source revisions, isolation, TTL, invalidation and limits; disable when slower than recomputation. Compact payloads without losing evidence. No claim of GPT quota or token savings without observable measurement.

END_SECTION_03_ROUTING_RETRIEVAL_CLASSIFIER

# 04 DATABASE LIFECYCLE

Complete SQLite schema and migrations for tasks, attempts, routing, validation, events, metrics, models/adapters, datasets, training/evaluation, benchmarks, artifacts, cache, retrieval, security and configuration. Use foreign keys, transactions, indexes, WAL where appropriate, bounded lock handling and integrity checks. Implement backup/restore, retention, deletion, export, migration upgrade and crash recovery; test real round trips, interruption, corruption handling and concurrent access. Keep operational memory separate from training data. Do not store unnecessary secrets or private conversation content. Document data ownership, storage paths and session persistence limitations.

END_SECTION_04_DATABASE_LIFECYCLE

# 05 TRAINING AND MODEL QUALITY

Preserve real CPU LoRA capability; reproduce smoke test if resources permit. Use independently licensed human-authored or user-authorized data and deterministic non-LLM transformations of permitted material. Record source revision, license, attribution, hash, allowed use and transformations; deduplicate exact/normalized train/dev/test, prevent leakage. Do not use OpenAI outputs, corrections, rankings, rewards, evaluations or selection judgments as model training material or signals. Block training if provenance is unresolved. Qwen3-1.7B primary; smaller fallback if needed; 4B training only if measured feasible and justified. Verify HF training weights vs GGUF inference. Implement reproducible seed, tokenizer, label masking, optimizer, gradient monitoring, checkpoint/resume and resource stop conditions. Compare baseline, 3/10/30/100/300 steps only as justified by dev learning curves; stop for unsafe memory/disk, nonfinite loss, overfitting or no benefit. Measure actual parameter changes, loss, accuracy, time, RSS and checkpoint size. Investigate historical PEFT/GGUF 5/10 agreement: identical base revision, tokenizer, template, special tokens, thinking mode, greedy decoding, stop conditions, LoRA scaling/targets/dtype, quantization and conversion. Compare base and adapted outputs in both runtimes; distinguish numerical differences from defects. Test GGUF activation and rollback. Registry: candidate/evaluated/approved/active/rejected/deprecated/rolled-back, hashes, compatibility, dataset/config/evaluation evidence, atomic switching and last-known-good. Keep rejected adapter disabled. Compare classical ML, retrieval, prompt-only, RAG and LoRA; useful training is not guaranteed and no adapter promotion is mandatory.

END_SECTION_05_TRAINING_AND_MODEL_QUALITY

# 06 API FRONTEND REALTIME

Complete typed loopback backend with health/readiness, tasks/status/cancel/history, models/registry/lifecycle, metrics/routing/validation, training, benchmarks, retrieval/cache, artifacts and configuration. Provide OpenAPI or equivalent contract, consistent errors, pagination, size limits, timeouts, concurrency and access controls. Build functional HIR Studio with overview, task execution, models, training lab, benchmark lab, MCP explorer, retrieval/memory and security/diagnostics. Include landing/onboarding and quickstart explaining actual capabilities. Real backend data only; distinguish historical/current/unavailable. Responsive mobile/desktop, keyboard navigation, focus, accessible labels, loading/empty/error states, confirmations, working controls. SSE or WebSocket with bounded history, reconnect and actual events for task states, CPU/RAM/disk, queue, models, training and errors. Verify browser rendering, keyboard flows, mobile layout and end-to-end task submission/cancellation using supported browser tooling; capture real screenshots/traces. If unavailable, mark browser checks BLOCKED, not PASS. No fake metrics or screenshots.

END_SECTION_06_API_FRONTEND_REALTIME

# 07 SECURITY RECOVERY

Threat model and test controlled fixtures for prompt injection, traversal/symlinks, unsafe archives, arbitrary commands, unauthorized files, SQL injection, XSS, oversized requests, resource exhaustion, malformed MCP, secret leakage, cache/dataset poisoning, artifact tampering and unauthorized model activation. Loopback default; no unauthenticated public exposure. Allowlisted tools, explicit approval for destructive/external actions, redacted logs, integrity checks. Test managed inference/MCP/gateway crash, bad model/adapter/config, timeout, cancellation, database lock, interrupted training/checkpoint, low RAM/disk, unavailable network/dependency, failed validation and dashboard disconnect. Bounded recovery, no unrelated process termination, no orphan managed processes. Resolve critical defects or block affected release. Scan dependencies, licenses and secrets; SBOM where supported; distinguish unavailable scans.

END_SECTION_07_SECURITY_RECOVERY

# 08 RESEARCH REBUILD BENCHMARK

For every failed subsystem: preserve baseline, root-cause analysis, research primary sources (official docs/repos/papers, versions, URLs), define hypothesis and predeclared metrics, repair or rebuild affected component, rerun regression and independent evaluation. Full redesign only if evidence shows fundamental failure; preserve verified work. Compare simpler alternatives, including classical ML and deterministic algorithms. Maintain experiment history with seeds/config/commands/raw results and decisions. Do not repeat failed experiments without new hypotheses or tune on final test. Stop bounded loops for no progress, disproven hypothesis, superior alternative or resource/safety limits. Benchmark at least 300 new representative held-out tasks where feasible, including computation, structured data, retrieval, classification, extraction, repository/log/config, tool calls, multistage and adversarial cases. Compare direct GPT (actual only), deterministic+fallback, 1.7B, 4B, retrieval, RAG, LoRA and adaptive where relevant. Report accuracy, abstentions, silent errors, coverage, retries, escalations, median/P95/P99 when justified, cold/warm latency, throughput, RSS, CPU, tokens where observable, payload, training cost and complexity. Separate local from end-to-end GPT timing. Disable unhelpful routes. GPT quota/billing/token/latency unavailable must be UNOBSERVABLE. Run Rust fmt/clippy/test, Python tests/lint, API/MCP/DB/security/frontend/e2e/regression/property tests as applicable. Do not remove failing tests to pass.

END_SECTION_08_RESEARCH_REBUILD_BENCHMARK

# 09 REPOSITORY ORGANIZATION

Use provisional identity Hybrid Intelligence Runtime (HIR), repo hybrid-intelligence-runtime, CLI hir, HIR Studio, HIR Lab, initial proposed SemVer 0.1.0. Check naming conflicts where possible; no trademark claims. Remove V10/V11/FINAL experimental labels from active product identifiers, preserve historical evidence and upstream names. Inventory files and map moves; checkpoint before refactor. Prefer apps/, crates/, packages/, configs/, schemas/, migrations/, models/manifests/, datasets/manifests/, benchmarks/, experiments/, tests/, examples/, scripts/, docs/, reports/, .github/. Use coherent Rust workspace and Python packaging; avoid empty/artificial modules. Separate public source from private runtime state, weights, caches and logs. Clean dead code, duplicate modules, broken references and hardcoded paths without deleting verified functionality. Regression test after moves. CLI: doctor/bootstrap/start/stop/restart/status/health/run/batch/cancel/models/model inspect/activate/rollback/train/evaluate/benchmark/mcp/studio/metrics/backup/restore/test/export/resume; document only actual commands, help and exit codes. Idempotent scripts and pinned locks. Local Git only; preserve history/attribution, no invented author, no destructive rewriting or remote publication.

END_SECTION_09_REPOSITORY_ORGANIZATION

# 10 DIRECTORY DOCUMENTATION

Every maintained project directory and subdirectory recursively must have a meaningful README.md, including source directories, tests, scripts, configs, schemas, migrations, manifests, docs, reports and GitHub workflows. Exclude generated/build/cache/vendor/virtualenv/Git internals and unchanged third-party directories with explicit reasons. Explain actual purpose, responsibilities, file map, dependencies, integration, execution flow, configuration, verified usage/tests, security/performance/limitations as applicable. No boilerplate duplication or invented commands. Link parent/child/dependencies using valid relative links. Root README English, README.mn.md Mongolian overview, docs/INDEX.md and PROJECT_MAP.md. Create scripts/check_documentation.py to detect missing/empty/placeholder README, broken relative links, missing files and obsolete active names (allow historical references); integrate local checks and CI. Generate reports/documentation_audit.json with counts, exclusions, coverage and status. Require 100% applicable directory coverage and no broken internal links. Human/semantic review remains necessary beyond automated checks.

END_SECTION_10_DIRECTORY_DOCUMENTATION

# 11 OPEN SOURCE AND DEPLOYMENT

Prepare README, CONTRIBUTING, CODE_OF_CONDUCT, SECURITY, SUPPORT, CHANGELOG, ROADMAP, CITATION.cff, LICENSE or proposed license pending approval, NOTICE, third-party/model/dataset license inventories and attribution. Apache-2.0 proposed only for authorized original code; verify redistribution rights, block unresolved assets. No invented maintainer/contact/author. Gitignore secrets, weights, runtime DB/WAL, logs, checkpoints, caches and build outputs; preserve locks/migrations/tests. GitHub Actions CI/security/release, issue and PR templates, Dependabot where appropriate; least privilege, pinned actions, no secrets in untrusted PRs, lightweight tests without weights, optional real-model jobs. Remote CI not PASS unless actually run. Document architecture, API/MCP, routing, DB, training, provenance, registry, threat model, benchmark, recovery, Work integration, Debian and Arch Linux setup, ADRs and research. Test isolated archive install/build, Python environment, DB init, CLI, runtime, MCP, deterministic task, model inference, dashboard, training smoke if feasible, shutdown/restart, backup/restore and rollback. Provide model-free development mode clearly labeled; verified model download/checksums for real inference. Future Work bootstrap must not assume persistence. Prepare publication checklist, topics, description, release notes and owner approval blockers; do not create/push/publish remote repo without explicit authorization.

END_SECTION_11_OPEN_SOURCE_AND_DEPLOYMENT

# 12 FINAL AUDIT AND RELEASE

Perform fresh requirement-by-requirement audit of actual code and evidence. Search TODO/FIXME, mocks, fake metrics, unimplemented endpoints, disabled tests, broken links, secrets, unsafe loops and errors; distinguish intentional fixtures. Mandatory gates: repository integrity; runtime/MCP and real delegation; deterministic regression and no observed critical silent errors in accepted routes; compliant reproducible training smoke; adapter conversion/parity investigation and rollback; API/dashboard/realtime and browser UX; DB lifecycle; security/recovery; clean deployment; fair benchmarks; README coverage; open-source readiness. Failed experimental adapter/classifier may remain disabled if core is verified; mandatory missing functionality cannot be hidden. Produce hir-0.1.0-source.tar.gz, public-release-ready archive, evidence archive, optional redistributable adapter archive, SHA256SUMS, acceptance matrix, environment/model/dataset manifests, benchmark/security/documentation reports, research/experiment history, ADRs, known limitations and RESUME.md. Verify extraction and hashes, exclude secrets/private logs/unauthorized data/large weights. Final Mongolian report: architecture, stack, repository, actual capabilities, historical vs reproduced evidence, raw metrics, training/parity, rejected experiments, security, UX, DB, CI, licensing, clean install, blockers, requirement counts and artifact links. Status: VERIFIED OPEN SOURCE RELEASE only if all relevant gates and authorization conditions met; VERIFIED CORE — PUBLICATION APPROVAL REQUIRED; VERIFIED CORE WITH EXPERIMENTAL LIMITATIONS; PARTIAL RELEASE; BLOCKED RELEASE. Never claim full production readiness beyond tested scope. Schedule: recover/audit 0–2h; runtime/DB 2–6h; classifier/training/parity 6–10h; API/UX 10–14h; benchmarks/security/recovery 14–19h; repo/docs/CI/install 19–22h; audit/package 22–24h. Reallocate based on evidence, checkpoint each phase, do not wait artificially. If session ends, preserve state and exact resume commands. START EXECUTION NOW.

END_SECTION_12_FINAL_AUDIT_AND_RELEASE
