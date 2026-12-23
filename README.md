# MIDAS – Stellar Treasury Sentinel v0.9

See [strong-model benchmark and wallet commissioning](README-v0.9.md) and [human Testnet wallet setup](WALLET-TESTNET.md). Historical milestones follow.

# MIDAS – Stellar Treasury Sentinel v0.8

See [independent AI council and jury demo](README-v0.8.md) and [3-minute jury walkthrough](JURY-DEMO.md). Historical milestones follow.

# MIDAS – Stellar Treasury Sentinel v0.7

See [live portfolio and liquidity scenarios](README-v0.7.md). Historical milestones follow.

# MIDAS – Stellar Treasury Sentinel v0.6

See [v0.6 stress, receipt monitoring and external signing](README-v0.6.md). Historical milestones follow.

# MIDAS – Stellar Treasury Sentinel v0.5

See [v0.5 evidence-bound review and scenario lab](README-v0.5.md). Historical verified milestones follow.

# MIDAS – Stellar Treasury Sentinel v0.4

See [v0.4 human-review contract and private demo](README-v0.4.md). The verified v0.3 milestone remains below.

# MIDAS – Stellar Treasury Sentinel v0.3

**Evidence-first treasury monitoring for Stellar Testnet.** A read-only agent checks scoped invoice reconciliation, tracks incident lifecycles across process restarts and allows a trained ML model to route natural-language questions to deterministic report tools. Separately, a disposable-account harness proves that a real Testnet payment can be made and reconciled.

## Verified milestone (23 December 2026)

- A controlled **7.25 XLM Testnet** payment succeeded, ledger 6402016, invoice MIDAS-fcd42a166d1c10 issued before payment. Balance delta exactly 7.25 XLM, eight checks passed, reconciliation MATCHED. [Transaction](https://stellar.expert/explorer/testnet/tx/bef9a56a9d53f1a13e56946c03a35411685eed9bf3073e0394beabf4072c08eb). See `CONTROLLED_TESTNET.json` and the original issued invoice artifact.
- Actual trained local machine-learning model: word/character TF-IDF + logistic regression, 80 training queries and 32 disjoint manually authored Italian/English held-out queries. Raw accuracy 29/32 (90.625%); 28/28 correct among accepted queries at threshold 0.5, 4 abstentions. Small synthetic benchmark, not independent validation; confidence scores not calibrated. This is a classifier, not a generative LLM.
- **56 automated tests passed** (see TESTS.txt). Live known-invoice recheck: MATCHED, agent WATCH, persisted journal reopened with identical decision and head (ledger 6402065; PERSISTENT_LIVE.json).
- SQLite decision memory: transactions, deterministic replay, hash chaining, private storage permissions, ledger watermarks and incident states preserved across reopening. An external trusted head is needed to detect whole-tail deletion or rewriting; this is not immutable blockchain storage.
- The model cannot access keys, initiate a payment, or execute a proposal. All report answers come from the deterministic policy engine. The Testnet payment harness is entirely separate.

## Run locally

Python 3.11+ recommended. Install dependencies in a virtual environment:

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python -m unittest -v
python learned_router.py
python render_v2.py
```

Open `index.html` for the v0.2 dashboard (synthetic and historical examples); see the v0.3 JSON evidence files for the newly verified milestones. UI visual/browser testing is not completed.

Read-only recheck of the controlled invoice (requires ongoing Testnet availability):

```sh
mkdir -m 700 private
python persistent_demo.py private/state.db
```

Each run records a fresh account observation and the known invoice, then closes/reopens the journal and verifies its head. Store the returned head separately for later integrity checks; the demonstration anchors its own just-written entry, not an externally retained anchor from a prior run. The reported nominal balance is not spendable liquidity. Fixture payment history may disappear after Testnet resets.

Optional controlled reproduction: `controlled_payment.py` creates two random disposable Testnet accounts using Friendbot, writes a new invoice and submits one payment. It never uses mainnet. Running it again creates a NEW payment, not a read-only check. Existing evidence files deliberately block accidental reruns in the release directory; reproduce only in a clean separate directory. Do not copy production keys or modify the endpoints. No private keys are committed.

## Architecture and limitations

Horizon observation → scoped reconciliation → deterministic agent → SQLite journal + independent head verification → allowlisted trained question classifier → read-only human review. The live observation is scoped to the known invoice and account, not complete account history; no price feed, production funds, mainnet custody, live autonomous deployment, or Soroban contract. Optional Ollama adapter is mock-tested only. See `README-v0.2.md` and `README-v0.1.md` for historical versions; their milestone statements refer to those versions.

For a competitive submission: independent real-world intent evaluation including adversarial cases, calibrated confidence, a complete bounded ledger ingestion pipeline, owner-configured reserve policies, deployment and real browser tests, CI and a short judge-facing demo. No competition submission is implied by this repository.
