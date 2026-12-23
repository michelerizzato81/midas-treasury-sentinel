# v0.6 — Quantitative stress, durable receipt monitoring, external review

Testnet only. No Mainnet funds, no autonomous payment or signature.

## Synthetic stress lab

Run `python stress_engine.py` (see STRESS_REPORT.json). Three seeded 30-day scenarios, 10,000 paths each, $20,000 stable inventory and $30,000 volatile inventory. The model separately measures market repricing loss, liquidity shortfall after operating outflow and reserve-floor breach ($10,000). Liquidity uses a synthetic monetizable fraction and haircut, not executed sales. Results are illustrative, uncalibrated, not a financial forecast.

| Scenario | Cash shortfall | Reserve breach | Market loss VaR 95% | Market loss ES 95% |
| --- | ---: | ---: | ---: | ---: |
| Baseline | 0% | 0% | $8,647.33 | $10,262.83 |
| Market shock | 0% | 30.51% | $22,902.10 | $24,210.38 |
| Combined shock | 91.23% | 99.88% | $29,148.62 | $29,998.23 |

## Receipt monitor

`python monitor.py` runs one check of two fixed public Testnet receipts, compares receipt fields and records transitions in a private local SQLite database. VERIFIED, MISMATCH and UNAVAILABLE are distinct; a Testnet reset/outage does not establish fraud. The dashboard's read-only /api/monitor reports freshness and recent transitions. It does not monitor current wallet balances or current contract state. Install the two example systemd user units in deploy/ for a checkout at ~/midas-stellar-demo, after reviewing the paths. Alerts are in the dashboard and journal; no external push notifications.

## External signer handoff

wallet_review.py verifies the registered instance Wasm, reviewer and live proposal state before preparing a single Testnet approval operation for an unexpired pending proposal. It checks the signed envelope against the exact transaction hash and reviewer signature; there is no submission method. See `python wallet_review.py --help`. Historical contract was observed Revoked and preparation was refused (WALLET_INSPECT.json, WALLET_REJECTION.json). The signature checks were tested using a disposable offline test key, not a real human wallet session. Actual human approval requires a new eligible pending proposal and a reviewer-controlled funded Testnet account. Never expose a secret seed.

## Reproduce

Install requirements, run `python render_v6.py`, `python -m unittest -v`, and `node test_review_ui.mjs`. 96 Python tests passed on 23 December 2026; the JavaScript test uses mocked DOM. Existing Soroban contract source unchanged. See TESTS-v0.6.txt.
