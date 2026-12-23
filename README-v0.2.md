# MIDAS Stellar Treasury Sentinel v0.2
23 December 2026 | independent prototype for Stellar Hacks: Full Orbit

## What's new
- Public Stellar Testnet reading verified: account payment listing, operation, successful transaction, memo, asset/issuer and amount cross-checked. A retrospective synthetic invoice derived from the observed payment verified exact matching.
- Read-only live agent review verified on account ledger 6401931. A single authorized trustline asset was observed; no reserve threshold was applied to the public third-party account. WATCH is a bounded fixture decision, not a financial or operational assertion about the account.
- Seven-event deterministic incident replay: WATCH, INVESTIGATE, persistent incidents, ABSTAIN on incomplete or regressed evidence, recovery and resolution. A source watermark withstands incomplete observations. Hash-linked report provenance identifies serialized inputs, not cryptographic proof of the blockchain data. State is in memory only.
- Treasury policies compare nominal amounts by exact asset/issuer; they do not value portfolios, infer transferable liquidity, or recommend investments. No signing, custody, transfer, trading, or execution interface.
- Optional local Ollama classification routes the question to one of four read-only report tools. Model output is a tool name only; it receives no portfolio data and is neither trusted for arithmetic nor allowed to take actions. Mock-tested; an actual model was not invoked. Deterministic fallback always available.
- Dashboard: synthetic reconciliation + selectable seven-step agent replay + read-only query selector + separately labelled historical Testnet evidence.

## Reproduce
Python 3.10+ standard library. No installation or API key needed for offline use.
```sh
python3 -m unittest -v
python3 sentinel.py > demo.json
python3 agent.py > AGENT_REPLAY.json
python3 render_v2.py
```
Open index.html. All displayed synthetic report data originate in the engines. Current environment could not launch Chromium (binary unavailable), so interactive UI needs visual/browser verification.

Live probe (historical public Testnet transaction, may eventually expire as Testnet resets or Horizon prunes data):
```sh
python3 live_probe.py 27495968312156161 bdab59a5248efa82daa8a7a8a1644ec01e4b09a13cf56d0fc2a42ce3db2a7872 GDV5IF2RFCLF3LP24R5VMO2EU5XAA6KYFTYQMRBRQAUPW75UH3JAV6WQ
python3 live_agent.py
```
LIVE_TESTNET.json and LIVE_AGENT.json are captured observed results, not fabricated fixtures (the invoice is retrospectively generated and deliberately synthetic). Live checks are limited, not a user-owned wallet or a controlled end-to-end payment. The live agent reuses the known historical fixture, not a fresh full-account reconciliation. See original README for existing adapter limitations; its statement of no live validation applied to v0.1.

## Results
42 automated tests pass, including wrong issuer, double payments, conflicting replay, amount exactness, account checksum, mocked Horizon adapter, evidence age, ledger regression, mode change, suspension/resolution, hash chain, tool allowlist and fallback. Seven decision statuses captured in AGENT_REPLAY.json. Historical captured live checks: 6/6; live agent WATCH with no execution.

## Competition milestones still required
1. Independent controlled Testnet invoice issued before payment, separate disposable test accounts and verified receipt; no mainnet funds. Add expiry, time window and partial payments.
2. Run an actual local model evaluation across multilingual questions, adversarial requests and fallback, with recorded results. The deterministic policy engine remains authoritative.
3. Persistent incident journal, clear distinction between asset balance and available reserve, account(s) configured by owner, scoped reconciliation with ledger/clock bounds and explicit incomplete history.
4. Reviewer-ready English demo video, live URL, browser verification, new repository with CI. Confirm eligibility and submission details with the official competition organizer before submitting. Existing Solana repository unchanged.

Official Stellar docs:
https://developers.stellar.org/docs/data/apis/horizon/api-reference/resources/accounts
https://developers.stellar.org/docs/data/apis/horizon/api-reference/structure/consistency
https://developers.stellar.org/docs/data/apis/horizon/api-reference/retrieve-a-ledger
Competition: https://www.risein.com/programs/stellar-hacks-full-orbit
