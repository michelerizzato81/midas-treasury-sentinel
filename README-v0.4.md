# MIDAS v0.4 — human review and private demo

- Soroban approval registry source at `contracts/approval`: atomic constructor with distinct operator/reviewer, amount cap in XLM stroops, unique numeric IDs, bounded expiry and revocation. No transfers, token calls, custody, spending authorization, upgrade or role rotation. Contract instance storage deliberately limited to 100 proposal records; TTL/archival and production migration require additional work. Rust tests defined; see build evidence before claiming any successful execution or deployment.
- Optional generative routing experiment: `llm/router.mjs` uses SmolLM2 135M Instruct ONNX q4 via Transformers.js, exact allowlisted output, otherwise fallback. Does not receive financial evidence or signing keys. The existing deterministic engine remains authoritative. See run results if present; never interpret a model label as authorization.
- Dashboard v0.4 shows captured controlled payment and persistent journal, with explicit live recheck of the fixed public Testnet transaction. Server has no file browsing, no upload, no wallet, no execution route; it exposes only `/`, `/health`, `/api/payment` with a 60-second transaction-check cache.

## Run

```
python render_v4.py
python -m unittest -v
python demo_server.py
```

Open http://127.0.0.1:18765. To host privately, use a specific Tailscale IPv4 address (never 0.0.0.0). The demo does not contain real treasury credentials or personal data. Tailscale ACLs govern access; HTTP within the encrypted tailnet is not public TLS.

Rust: `cd contracts/approval && cargo test --locked && cargo build --locked --target wasm32v1-none --release`. Contract is not deployed; authorization and build must be tested before any Testnet deployment. Generative model: `cd llm && npm install && node router.mjs` (downloads public model weights; no API credential needed).

Official contract documentation: https://developers.stellar.org/docs/build/smart-contracts ; model: https://huggingface.co/onnx-community/SmolLM2-135M-Instruct-ONNX-MHA .
