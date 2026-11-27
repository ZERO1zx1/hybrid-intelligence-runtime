# Rust inference gateway

`main.rs` starts and supervises only its own loopback inference child, bounds request bodies and deadlines, and serves health and SSE. `scheduler.rs` supplies the one-active-request bounded dispatcher. A waiting job moves ahead after four younger requests overtake it. The [binary subdirectory](bin/README.md) contains a separate deterministic computation process. Run `cargo test --locked` and the root `queue_probe.py` after building. Upstream HTTP cancellation does not establish the precise model stop time.
