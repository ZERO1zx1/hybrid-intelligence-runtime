# Local deployment

Use Python 3.12, stable Rust with edition 2024 support, Git and a C/C++ toolchain. Debian users need build-essential, python3-venv, curl and a supported Cargo. On Arch use base-devel, Python, Git, curl and rustup or packaged Rust. Package installation is operator-controlled. The tested setup was Debian in Work; Arch has not been executed.

Run `./hir bootstrap` for model-free deterministic tools. Use the existing pinned model bootstrap or independently verified model paths for inference. Keep the loopback ports private. For temporary Work environments, preserve desired source/evidence separately and rerun bootstrap on a new session; state persistence was not verified.

The browser probe uses Playwright Core with a sandbox-enabled Chromium executable and a slow controlled backend. Real-model inference is verified separately. Browser binaries and Node dependencies are not packaged.
