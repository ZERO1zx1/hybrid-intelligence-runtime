# Model-free CI

`check.yml` builds the Rust helper, installs the pinned Python lock, and runs pytest, docs checks and an MCP holdout. The checkout action is pinned to an immutable commit. No runtime state, model weights, publishing credentials, or untrusted PR secrets are needed. Remote execution remains unverified.
