# MIDAS v0.9 — Strong-model benchmark and public-wallet commissioning

**Stellar Testnet only. No Mainnet funds. No AI payment/execution capabilities.**

## Model upgrade and frozen benchmark

Two separate local Ollama models, Qwen2.5 7B Instruct and Mistral 7B Instruct v0.3 Q4_K_M, selected for Mac mini M4 16 GB. The isolated Ollama listener binds 127.0.0.1:11439, with a single loaded model/parallel request, and disk storage on the external Extreme Pro. No credentials or financial records are sent to the model. The real model downloads/benchmark run are distinct from source-code validation; no final accuracy claim without a completed report.

BENCHMARK_V09_DATA.json: 132 self-authored stratified synthetic cases frozen before inference (40 WATCH, 40 REVIEW, 40 ABSTAIN, 12 stale or tampered BLOCKED). 120 eligible per model, 240 inference calls, 12 excluded before inference. Includes current deficits, projected deficits, zero boundary, missing-data precedence and cold history. Raw synthetic account quantities given to reviewer; analyst receives calculated native liquidity. Neither sees ground truth, the other's output or real account data. JSON schema constrains output format, not correctness. Independent model families, not independent externally authored benchmark. Deterministic policy always prevails. Report tracks per-model decision and reason matches, invalid results, paired progress, healthy false escalations and unsafe monitor dispositions; no execution.

```sh
python benchmark_v09.py --generate > regenerated.json
python benchmark_v09.py --dataset BENCHMARK_V09_DATA.json --output private/benchmark-v09.json
```
Run on a suitably provisioned host with both named models in the local isolated Ollama server. The script verifies the dataset digest and reports installed model manifest digests, checkpoints each response, resumes only for same data/model digests, and pauses on three consecutive model errors. Do not interpret deterministic vetoes as LLM accuracy. The v0.8 jury replay has small captured-model scores; it is not updated with placeholder 7B outputs.

## Partial actual Mac inference

BENCHMARK_V09_PARTIAL.json is a timestamped early snapshot, not the final benchmark: Qwen 24/28 decision matches, 21/28 reason matches, zero invalid output; Mistral was still downloading. This is not directly comparable to the prior six-case experiment. Full report continues in a checkpointed local Mac job.

## Detailed benchmark audit

The checkpoint is preserved in BENCHMARK_V09_CHECKPOINT.json, with complete local model responses captured to date. Run `python benchmark_analysis.py BENCHMARK_V09_CHECKPOINT.json` to validate the frozen digest, verify recorded raw outputs and summary, and generate BENCHMARK_V09_ANALYSIS.json and benchmark.html. The dashboard exposes the latter at /benchmark. It separates per-model accuracy, false WATCH decisions, pair agreement/disagreement, and deterministic policy vetoes. A partial checkpoint never implies both models ran. Timings include model overhead and are descriptive only.

## External signer Testnet rehearsal

WALLET_V09_REHEARSAL.json records a new real public Testnet registry, registered pending proposal, separately generated reviewer signature verified against prepared unsigned XDR, submitted approval, direct Approved readback and subsequent Revoked readback. The human wallet did not sign. See [wallet guide](WALLET-TESTNET.md) for user-controlled wallet creation and commissioning after public address is supplied. New constructor allows public reviewer designation by operator only; previous mutual-auth registry unchanged. Designation is not consent. Approval still requires reviewer's signature and explicit action. Neither registry moves any funds (only test network fees). The new Wasm hash is pinned alongside historical known hash.

## Validation

Python tests for benchmark dataset, isolation, gate and structured output; existing wallet signature tests; Rust tests for both registries. GitHub CI does not download the two 7B models or run a network transaction. Live proof and benchmark report, when completed, are separate. See TESTS-v0.9.txt and the proof artifact.
