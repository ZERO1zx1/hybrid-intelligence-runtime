# Known limitations

The authoritative 13-section HIR plan is complete. The release is partial because several technical and publication gates remain open.

- Queue state and SSE snapshots are in memory. There is no durable task-event replay or complete persisted runtime state machine. Actual upstream cancellation was independently observed for one non-streaming 1.7B request; broader contexts and 4B were not characterized.
- HIR Studio has real overview, live snapshots and task submit/cancel. Training and benchmark labs, full registry UX, rich diagnostics and a comprehensive OpenAPI surface remain incomplete.
- Receipt DB lifecycle is exercised. It is not a full store for all task attempts, configuration, security events, model lifecycle and training entities. SQLite backups exclude content-addressed blobs.
- The optional classifier only suggests a category. Six OOD sentinels and 20 parity rows do not validate general OOD behavior. Existing focused CPU LoRA is reproducible; quantization parity investigations, full optimizer resume and model promotion remain incomplete.
- The 300-case benchmark is synthetic. Comparative new direct GPT/RAG/LoRA execution and a representative multistage corpus are missing. GPT usage/quota are unobservable.
- The gateway trusts the local loopback namespace. Multi-user auth, exhaustive vulnerability/license and threat audits, atomic registry switching, cross-session persistence and native ChatGPT registration are unverified.
- Remote CI and publication have not occurred. License, redistribution and maintainer attribution need explicit owner approval.
