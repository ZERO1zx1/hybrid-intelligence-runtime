# Local API contract

The Rust gateway listens on 127.0.0.1 only. It assumes a trusted local namespace and does not authenticate independent local users.

| Endpoint | Request | Success |
|---|---|---|
| GET /health | No body | 200 with ready, available memory bytes and model |
| GET /events | Server-Sent Events | snapshot with active, queued, model and available memory bytes |
| POST /v1/chat/completions | JSON messages, max_tokens 1–256, temperature 0–1, chat_template_kwargs | Model response JSON with task_id and worker_model |
| GET /tasks/{id} | Live task ID | active, queued or cancelling |
| DELETE /tasks/{id} | Live task ID | 202 cancellation accepted |

Send X-Task-Id to identify a request and X-Task-Priority 0–2 to override default 1. IDs are unique while active or queued. A failed HTTP request can have an empty response. The UI displays the status code. The gateway returns 409 for duplicate or cancelled requests, 429 for a full queue or SSE connection limit, 504 for a gateway deadline, and 404 for missing task state. Queue state is not durable. SSE provides current snapshots, not replay IDs. The MCP wrapper exposes selected task, deterministic and retrieval tools. Receipt administration remains a local CLI.
