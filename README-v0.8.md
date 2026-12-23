# MIDAS v0.8 — Independent local AI council and jury replay

**Testnet only. No signing, submission, funds transfer, private keys or autonomous execution.**

The council invokes two local, separately loaded, open-weight language models: Qwen2.5-0.5B-Instruct as analyst and SmolLM2-135M-Instruct as reviewer (ONNX q4, Transformers.js 3.8.1 CPU). Each receives only bounded integer counts derived from the verified frame. The analyst uses available liquidity, the reviewer independently compares balance against reserve plus selling liabilities. Neither receives the other output or the deterministic decision, account addresses, labels, secrets or free-form user input. The processes are sequential to reduce memory; they are logically independent, not separate hosts. This is classification, not a fully general autonomous LLM agent.

The deterministic gate verifies the evidence digest, network, arithmetic and existing policy, skips stale/invalid frames, and prevents execution. Model errors, invalid outputs, disagreement or unavailable models can only force human review on otherwise monitorable evidence. Missing observations always abstain. A digest is consistency evidence, not proof of authenticity against a complete rewrite. Both public Testnet and self-authored synthetic samples are kept separate. The local small models are experimental; see baseline and revised reports, including mistakes.

## Jury demo

Open jury.html directly for offline replay or /jury on the private dashboard. Select from eight scenarios (one captured real Testnet portfolio, seven explicitly synthetic cases); see raw model responses, independent policy and the safe final disposition. Download evidence JSON locally. No new inference happens in a browser. Public chain receipt links are historical. The live monitor at / remains active; the replay is captured, not a real-time model feed. See JURY-DEMO.md for a three-minute presentation.

## Reproduce model inference

Run on a suitably provisioned workstation. Do not start a resource-heavy continuous inference service on a production or shared server. The two cached ONNX files use about 925 MB combined (plus dependencies and runtime RAM). Model cache bootstrap requires network; subsequent inference uses local files only.

```sh
cd llm
npm ci
# Optional explicit download, only if not already cached:
node cache_council_models.mjs
cd ..
python council_cases.py > COUNCIL_CASES.json
python council.py --cases COUNCIL_CASES.json > new-report.json
# Baseline prompt:
python council.py --cases COUNCIL_CASES.json --worker-script llm/council_worker_baseline.mjs > baseline-replay.json
# On a host with a fresh local portfolio database:
python council.py --live > live-report.json
```

Set MIDAS_MODEL_CACHE to the local cache directory if necessary. Reports contain individual ONNX weight SHA-256 hashes, raw output and timing; model revision/configuration is not fully content-pinned. No claim of independent accuracy validation — both prompts were evaluated on the same small fixtures and the revised prompt is exploratory. For a refreshed offline replay replace COUNCIL_REPORT.json with the desired captured report, then run python render_v8.py. Do not publish private watchlists or live user portfolio data.

## Validation

Python tests cover the deterministic gate, fail-closed model behavior, input minimization, model disagreement, stale data and tampered evidence. Node mock-DOM tests cover case selection, block and export. Optional jury_browser_check.py performs an actual Chromium smoke test where installed. CI does not download the large model weights or rerun LLM inference: the inference reports are captured separately. No production deployment or independent security audit.

The v0.7 live portfolio and receipt timers are unchanged. Heavy LLM inference is not scheduled on ATHENA; replay and CLI are separate. A real external human wallet approval still requires a new eligible pending proposal and separate human reviewer.
