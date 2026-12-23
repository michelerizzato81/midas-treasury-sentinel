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

Rust: `cd contracts/approval && cargo test --locked && cargo build --locked --target wasm32v1-none --release`. A disposable approval registry is deployed on Testnet; see the verified lifecycle below. Do not deploy to Mainnet. Generative model: `cd llm && npm install && node router.mjs` (downloads public model weights; no API credential needed).

Official contract documentation: https://developers.stellar.org/docs/build/smart-contracts ; model: https://huggingface.co/onnx-community/SmolLM2-135M-Instruct-ONNX-MHA .

## Observed results

64 Python tests passed, including HTTP allowlist and path rejection (TESTS-v0.4.txt).
ATHENA private demo deployed and rechecked the actual transaction (ledger 6402016); separate Mac mini browser rendered its JavaScript-driven decision and invoice counters (BROWSER-v0.4.txt). No public deployment.
SmolLM2 executed locally, but the initial and revised experiments both scored 2/8 overall (two deterministic refusal guards; 0/6 correct ordinary intents). Initial and revised logs are retained. The model is not promoted to the operational agent. The existing trained classifier remains authoritative; the generative router is strictly an offline experiment. A second model experiment is available at llm/qwen_router.mjs.

The hybrid_router.py optional second opinion cannot override the learned classifier or report: agreement, disagreement or unavailable is metadata only. Four additional Python tests verify this boundary.

## 23 December build follow-up

Release Wasm built successfully (see BUILD_STATUS.txt). Native testing initially failed at a dependency compatibility issue, corrected in the locked dependency graph; CI reruns on the updated branch. Qwen's actual local benchmark (QWEN_BENCHMARK.json): 4/6 ordinary intents correct, 2/2 deterministic guard refusals; 6/8 overall. Neither generative model is authoritative.

## Verified Soroban lifecycle

Contract `CCS2MKDWKVMFOBT5PFXCYF7SKG62RASLCO74WVQY6CSAFGF73RRWAENU` deployed on Testnet. Five successful transactions including upload, deploy, propose, approve, and revoke. Readback on ledger 6402488 confirms Revoked and inactive. Two unauthorized actions rejected with enforcing simulation; over-cap, revoked approval and invalid expiry rejected using recording simulation without submission. Duplicate approval is covered by native tests, not proven on-chain. No token movement. Roles use disposable keys discarded at process exit; contract is a historical demo, not an operational wallet. See SOROBAN_TESTNET.json, SOROBAN_READBACK.json, SOROBAN_TESTS.txt.
