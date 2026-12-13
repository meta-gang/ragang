# Dependency Risk & Security Audit

기준일: Python 2026-08-20, npm 2026-12-13

## Overview & Policy

RAGANG implements strict security and dependency hygiene across both Python backend and TypeScript/React frontend environments:
- Zero live paid APIs required for testing and local execution.
- Deterministic fake adapters for regression suites.
- No plaintext credentials, tokens, or personal paths recorded in logs, errors, or serialized traces.
- Frontend dependency vulnerability tracking and classification.

---

## Python Backend Dependencies

| Package | Minimum Version | Purpose | Security Notes |
| --- | --- | --- | --- |
| `httpx` / `httpcore` | `>=0.28.1` / `>=1.0.0` | Async HTTP client for adapters | Safe timeouts, sanitized exception messages |
| `numpy` | `>=2.3.2` | Numerical computing | Finite float validation, NaN/Inf rejection |
| `scikit-learn` / `scipy` | `>=1.7.1` / `>=1.16.0` | Statistical & vector metrics | Standard metric calculations |
| `pymilvus` | `>=2.6.0` | Milvus vector DB integration | Verified readiness retry logic |
| `pymupdf` | `>=1.26.6` | Document ingestion parsing | Sandboxed parsing |
| `websockets` | `>=15.0.1` | Local dashboard IPC | Loopback-only binding (`127.0.0.1`) |

Backend test suite runs offline without external network dependencies.

---

## Frontend Dependencies (`frontend/`)

- `npm audit`: 0 critical, 0 high, 22 moderate package nodes from 7 advisories.
- The remaining advisories affect `css-what`, `glob` and `minimatch`, which are used only by build and lint tools. They are not part of the JavaScript shipped in `ragang/web/`.
- Patched versions that upstream packages do not request yet are pinned with `overrides` in `frontend/package.json`.

See [frontend/DEPENDENCY_RISK.md](../../frontend/DEPENDENCY_RISK.md) for each remaining advisory and the pinned versions.

---

## Security Practices for Contributors

1. **Never commit secrets**: API keys, tokens, personal paths, or vector store dumps must never be staged.
2. **Deterministic provenance**: Metric and run metadata record only public config names and module implementations.
3. **Local Loopback Protocol**: Dashboard and WebSocket servers bind to `127.0.0.1` by default and treat all incoming filenames as untrusted.
