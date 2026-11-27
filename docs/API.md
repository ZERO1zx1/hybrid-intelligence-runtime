# Local API contract

The Rust gateway binds to IPv4 loopback. Requests must use the configured
loopback Host and any Origin must match it. Processes under the same local
user are trusted. The gateway provisions a private bearer key for its llama.cpp
child. That key controls direct access to the child inference API.

| Endpoint | Request | Response |
|---|---|---|
| GET /health, /ready | No body | 200 if inference is ready, otherwise 503. Includes ready, available memory bytes and configured model. |
| GET /metrics | No body | Active and queued counts, available and total memory, logical CPU count, optional disk space for the journal. |
| GET /config | No body | Current resource and deadline configuration with no key or model path. |
| GET /models | No body | Model manifest, configured model, provenance verification, automatic adapter policy. |
| GET /training/gate | No body | Fixed held-out quality criteria and activation policy. |
| GET /benchmarks/summary | No body | Historical deterministic outcome counts and source filename. |
| POST /v1/chat/completions | JSON messages, max_tokens 1–256, temperature 0–1, chat_template_kwargs and optional response_format | Model response JSON with task_id and worker_model. |
| GET /tasks/{id} | Task ID | Latest durable status for that identifier. |
| DELETE /tasks/{id} | Live task ID | 202 cancellation accepted. |
| GET /tasks/events | after ≥ 0, limit 1–100 (default 50), optional tail=true | Ordered events, next cursor, oldest retained and latest sequences. |
| GET /events | Optional nonnegative Last-Event-ID | SSE snapshot, task and reset events. |

Send X-Task-Id for client-assigned task IDs and X-Task-Priority 0–2 to
override default 1. IDs are unique in the live queue. Reuse after a terminal
state replaces the latest status record while its previous transitions remain
visible within the event window. States are queued, active, cancelling,
completed, cancelled, timed_out, failed, and interrupted. The deadline includes
queue time. Requests return 409 for an in-flight duplicate or cancellation,
429 when the queue or SSE slots are full, 504 for a deadline and 404 for an
unknown task. Errors use an error object with status and message. Readiness
503 carries the same health fields as readiness 200.

A new SSE stream starts with a snapshot carrying the current cursor. On
reconnect, the gateway replays task events after Last-Event-ID in sequence
order. If the supplied cursor has left the 4096-event window or is ahead of
the journal, a reset event includes the current snapshot and its cursor.

The journal defaults to .v102-state/gateway.sqlite3. Only task identifiers,
states and UTC timestamps are persisted. On gateway restart, unfinished
requests become interrupted and clients can submit a new request. The
model output and prompt are not saved in this journal. SQLite WAL transactions
commit each task transition and its corresponding event together. One active
gateway owns a given journal. Use the local `hir journal` CLI to verify,
export, back up or restore into a new file.

The MCP wrapper exposes selected task, deterministic and retrieval tools.
Gateway metrics are operational snapshots. The benchmark summary names its
historical source and the training lab exposes the actual acceptance gate.

Use `hir model activate FILE` to verify and select a pinned base model for the next gateway start.
`hir model rollback` swaps the desired and previous base selections atomically.
`hir serve --binary SERVER` reads the stored selection, while an explicit
`--model FILE` overrides it. Activated selections take effect on gateway start.
