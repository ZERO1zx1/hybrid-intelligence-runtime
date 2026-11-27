# 07 SECURITY RECOVERY

Threat model and test controlled fixtures for prompt injection, traversal/symlinks, unsafe archives, arbitrary commands, unauthorized files, SQL injection, XSS, oversized requests, resource exhaustion, malformed MCP, secret leakage, cache/dataset poisoning, artifact tampering and unauthorized model activation. Loopback default; no unauthenticated public exposure. Allowlisted tools, explicit approval for destructive/external actions, redacted logs, integrity checks. Test managed inference/MCP/gateway crash, bad model/adapter/config, timeout, cancellation, database lock, interrupted training/checkpoint, low RAM/disk, unavailable network/dependency, failed validation and dashboard disconnect. Bounded recovery, no unrelated process termination, no orphan managed processes. Resolve critical defects or block affected release. Scan dependencies, licenses and secrets; SBOM where supported; distinguish unavailable scans.

END_SECTION_07_SECURITY_RECOVERY
