# MIDAS v0.8 — 3-minute jury walkthrough (English)

**Opening (20 s).** Treasury monitoring should not trust a language model with a payment key. MIDAS observes public ledger evidence, uses AI for advice, and retains deterministic control.

**Proof (35 s).** Open the live dashboard. Show the real controlled 7.25 faucet-XLM payment and verified public receipt, then the current Testnet wallet observations. Explain that these tokens have no economic value and this is not a production treasury.

**Council (65 s).** Open /jury (or jury.html offline). Show the captured Testnet frame. The two local LLMs are independent processes, receive only bounded numeric facts, and cannot see each other's output. Show the raw answers, policy and final disposition. Switch to Current reserve shortfall: any incorrect model output cannot override HUMAN_REVIEW. Switch to Missing wallet observation: ABSTAIN. Switch to Modified evidence: both models are skipped because the deterministic evidence gate refuses it. Download the scenario JSON so the jury can inspect the digest and responses.

**Governance (35 s).** Show the historical Soroban lifecycle, including Revoked state. The original reviewer signature was automated with disposable Testnet credentials, not human wallet approval. No AI or dashboard route can execute a transaction.

**Close (25 s).** Evidence first, advisory AI second, deterministic gate always, a human for any real authorization. Next priorities: stronger independently validated models and actual human Testnet wallet approval.

Do not claim production readiness, financial forecast accuracy, model consensus when absent, or that the replay generates new model responses. For a live inference at a configured workstation, run the CLI described in README-v0.8.md.
