# Resume

1. Verify the released archives using SHA256SUMS. Extract the source and evidence into separate staging directories, retaining the original versions.
2. In the source root, run setup-core.sh. Use a known-good Rust toolchain and Python version from environment_manifest.json.
3. Run `.venv/bin/python project_audit.py` and `.venv/bin/python gateway_probe.py`. The former requires rg and sha256sum for independent checks.
4. To reproduce the trained parts, prepare the licensed input files using training/bootstrap-v11.sh. Read training/V11.md and use an isolated experiment directory. Retain the quality-failed artifact as experiment-only.
5. Obtain the missing original tail of Section 16 and Sections 17–35. Save the exact full prompt, import its requirements and re-evaluate statuses. Work next on priority queues and cancellation, production memory lifecycle, browser and accessibility tests, configuration rollout, and the independent deployment review for the classifier.
