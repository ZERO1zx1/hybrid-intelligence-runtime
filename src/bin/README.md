# Deterministic Rust helper

`verified-compute.rs` is the fixed arithmetic executable invoked by the Python verifier. It consumes bounded JSON from stdin. Build it with `cargo build --locked --bins` in the project root. The [benchmark](../../benchmarks/README.md) checks the arithmetic route against independent expected sums.
