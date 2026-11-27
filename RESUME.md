# Resume from the HIR checkpoint

1. Verify SHA256SUMS, then extract the source archive on a trusted local filesystem. The authoritative execution files are in directives/. Original V11.1 archives remain separate.
2. Run `./hir bootstrap`, `cargo test --locked`, `./hir benchmark`, and `.venv/bin/python scripts/check_documentation.py`. Use the pinned model bootstrap and local probes only when model files and RAM are available.
3. To repeat the integration probes, run `.venv/bin/python queue_probe.py`, `.venv/bin/python live_release.py`, and `.venv/bin/python scripts/probe_model_cancel.py` sequentially. They use overlapping private ports. Run the browser probe with a sandbox-enabled browser and Playwright Core.
4. Resume the remaining work by filtering ACCEPTANCE_MATRIX.csv for PARTIAL, BLOCKED, NOT_TESTED and UNOBSERVABLE. Prioritize durable queue/event state, complete model registry transitions, full API and dashboard labs, comprehensive recovery/security coverage and comparable evaluation.
5. Obtain explicit owner approval for code licensing, attribution and publication before creating or pushing any remote or publishing artifacts.

## Continuation checkpoint

The HIR 0.1.0 source adds a persistent gateway journal, SSE replay, a verified
base-model inventory, HIR Studio history and lab views, and loopback boundary
checks. Resume using the current acceptance matrix and the continuation
evidence report. The production adapter remains disabled. A full registry
lifecycle, broader live integrations, and publication gates remain open.
