# MIDAS v0.5 — evidence-bound agent review
23 December 2026
A deterministic reserve review produces an unsigned canonical JSON bundle that binds the synthetic evidence, reconstructed agent decision, selected action, Testnet contract, recipient, amount in stroops, and chain-ledger expiry. SHA-256 of the entire bundle is stored by the existing Soroban contract. Verification replays the agent and compares all relevant on-chain fields. The digest proves consistency with a particular registered package, not authenticity of an arbitrary off-chain source; only synthetic fixtures are permitted in this demo.

## Verified lifecycle
- New disposable contract: CADAENBGMGZJGTNWXQVIDXKDDFBXL4T3NH5UFDITDZMFBJMOGEXY55EM
- Synthetic XLM reserve: 9.5 under policy minimum 10, difference 0.5 XLM. This amount is attestation metadata only; no transfers.
- Proposal at ledger 6402539, approval at 6402540, revocation at 6402541. Readback at 6402542 confirmed final Revoked, inactive and identical commitment.
- Separate operator and reviewer authorization credentials generated in the disposable test harness, no keys retained. Reviewer signing was automated in this test, **not a human approval**. Two role-denial simulations were executed in enforcing mode; policy checks in recording mode. No negative simulation submitted.
- Source report: AGENT_SOROBAN.json; independently queried public chain readback: AGENT_SOROBAN_READBACK.json. Original v0.4 testnet upload reused; no new upload needed.

## Interface
`python render_v5.py` and `python demo_server.py` (local loopback by default). Read-only human review panel shows the proposal, evidence, chain receipts and final historical state. It lets the reviewer download an unsigned local JSON assessment with a reason; this draft is not signed, authenticated, persisted server-side, transmitted, or a request to change the historical on-chain state. Real separate reviewer wallet integration remains future work. No secrets, production endpoints, or transfer methods.

## Tests
76 Python unit tests, including 11 bridge assertions and a scenario-matrix test. 21/21 expected outcomes in ATTACK_LAB.json (self-authored synthetic scenarios, not an external audit). Existing 5 Rust tests unchanged. Run `python attack_lab.py`, `python -m unittest -v`; use `python soroban_readback.py AGENT_SOROBAN.json` for current public Testnet readback while historical state remains available. Reproduce the disposable lifecycle using `soroban_testnet.py` plus Wasm and `--agent-bridge --existing-upload SOROBAN_TESTNET_UPLOAD.json`; this creates a NEW Testnet instance and must never be confused with a read-only check.

One extra Node mock-DOM test validates that the download control only activates after both fields are supplied, exports the exact registered digest, and marks the review unsigned/unsubmitted. It is not a full browser interaction test.
