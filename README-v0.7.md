# MIDAS v0.7 — Live native-wallet surveillance and liquidity scenarios

The default watchlist contains the two public disposable accounts from the earlier controlled payment. Add a private local JSON watchlist at ~/.config/midas-stellar/watchlist.json, mapping labels to public G-addresses, up to 20 unique accounts. No keys or arbitrary endpoint URLs are accepted. It is not served by the dashboard; observed public addresses are visible on the private dashboard API. The monitor never signs or submits.

## Observation and liquidity

Horizon Testnet account records and latest ledger base reserve are read from fixed endpoints. Exact integer stroops: native balance minus selling liabilities minus base reserve × (2 + subentry_count + num_sponsoring - num_sponsored). Issued assets, Soroban holdings, fees, and off-chain obligations are excluded. This is a conservative accounting estimate, not guaranteed transferable funds. Account reads are not atomic; inconsistent last-modified ledger, changed base reserve, and unavailable data fail closed. Latest-state read-only monitoring, not full transaction indexing.

Every five minutes a fresh frame is stored in private SQLite; daily observations retain up to 31 days per watched account and 1000 frames total. Observed ledger regression resets history; resets not observable as regression cannot always be identified. Forecast requires at least eight consecutive daily observations, extrapolates median daily changes and worst observed negative daily change over seven days. No inferred probabilities. Daily samples are last observed each day, not exact midnight close.

Public Kraken XLM/USD spot last trade is kept separately for context; it is not multiplied by Testnet holdings and has no influence on policy. The ticker has no trade timestamp; observation timestamp is local. Failure does not imply zero market price.

## Two-stage policy review

Analyst emits ABSTAIN, WATCH or REVIEW; independent deterministic reviewer recalculates balance identity, projection arithmetic and policy, verifies the evidence digest, and can reject/veto. This is separation of logic, not two independent LLMs, not an external attestation, and a digest alone cannot prevent an attacker rewriting evidence and digest together. No execution capability. Existing AI routing/model evidence remains in previous milestones.

## Validation

Run python portfolio_benchmark.py to reproduce 308 synthetic rolling forecast origins across four scenarios. Baseline is unchanged balance. Targets overlap, scenarios are synthetic and results cannot establish real forecast accuracy. Run python render_v7.py, python -m unittest -v, node test_review_ui.mjs. Deploy examples are in deploy/; portfolio and receipt timers are separate.

External wallet preparation is still guarded by eligible unexpired pending proposal and separate human reviewer. Real human wallet approval is not completed; no secret is required or requested.

References:
- https://developers.stellar.org/docs/build/guides/transactions/sponsored-reserves
- https://docs.kraken.com/exchange/guides/overview
