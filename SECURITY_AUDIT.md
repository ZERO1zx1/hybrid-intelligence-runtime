# Tested security scope

Only the controlled Work namespace and owned subprocesses were tested. No external attack testing was performed.

- Archive audit rejected paths outside the extraction root and link/special entries before safe extraction. Originals remained intact.
- FTS searches accept tokenized literal terms from bounded input and search a fixed file allowlist. A symlink pointing outside the project was excluded in regression. Retrieved text is returned as data with source, line and digest.
- MCP validates operation types; unrecognized arbitrary execution is rejected. The deterministic engine exposes bounded fixed Rust arithmetic and parameterized SQL over supplied data. It does not evaluate arbitrary command strings.
- Gateway binds to loopback, bounds bodies and generation, rejects invalid JSON, and applies timeout and overload controls. The controlled fixture observed 429 and 504. Client-side cancellation was observed; immediate upstream generation cancellation was not established.
- The adapter path requires an explicit experimental flag. Default activation was rejected and a supervised experimental launch and rollback succeeded.
- SQLite receipts record IDs, route, status and timing. They do not retain original user request text. Do not use secret-bearing identifiers. Operational state and training inputs are separate.
- Full authentication, multi-user isolation, hostile local peer security, instance-wide cancellation, data deletion workflows, external exposure and comprehensive threat audit remain unverified.

The scheduler probe verified HTTP 429 on queue saturation, 409 for duplicate in-flight IDs, queued and active cancellation through the gateway, and successful forwarding after cancellation. The task inspection and cancellation endpoints are restricted by deployment to the trusted loopback namespace. They provide no authentication between local users.

HIR additions: the EOF-cancel probe used one owned, real Qwen 1.7B process and observed the backend cancellation log and idle slot. SSE is limited to 16 concurrent connections and exposes only current task counts, model and available RAM. Browser tests used sandbox-enabled Chromium and a controlled backend. UI model output uses textContent. The receipt store rejects non-SQLite snapshots, verifies its integrity and refuses to overwrite active files. A controlled child exited mid-transaction; the subsequent open observed no uncommitted receipt and accepted a new write. Candidate NPZ loads require local enablement, a matching hash, size ceilings, and no pickle deserialization. Network vulnerability coverage and full license review remain open.
