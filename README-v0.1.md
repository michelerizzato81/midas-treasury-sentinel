# MIDAS Stellar Treasury Sentinel — v0.1
**23 December 2026 · prototype · synthetic demonstration only**

A merchant treasury reconciliation prototype for Stellar, inspired by the documented evidence-first design of the earlier MIDAS Treasury Sentinel. This is a separate implementation (no code from the old repository was changed or copied). The initial feature is an invoice-to-payment reconciliation engine, not a complete treasury platform or an AI agent.

## Start here
Open `index.html` in a browser (no server, external resources or credentials). To regenerate:
```sh
python3 -m unittest -v
python3 sentinel.py > demo.json
python3 render.py
```
The sample contains four synthetic invoices, one correct payment, one wrong issuer, two distinct matching payments for one invoice, and one unmatched incoming payment. An exact operation replay is ignored; conflicting evidence suspends matching. No private customer or pharmacy data.

## Read-only Stellar testnet adapter
```sh
python3 sentinel.py --testnet-account PUBLIC_TESTNET_ADDRESS --invoices invoices.json
```
Use a valid public G-address and your own JSON array of invoices with memo (unique text), amount (decimal string, maximum seven fractional digits), asset (XLM or CODE:ISSUER), description. No keys. The adapter requests Horizon account payments and transaction details, checks destination and exact asset issuer, and examines at most three pages of 50 payments. No transaction submission. Fixture tests cover the adapter, **no live testnet verification yet**. The accessible history may be truncated by provider retention; OPEN means no matching payment in the obtained evidence, not proof of non-payment. An invoice's accounting settlement requires independent reconciliation (no invoices persisted, no legal guarantees). Time-window, issuer authorization, trustline status, partial and late payments, multi-operation invoice allocation and pagination beyond the bound remain unimplemented. Public endpoint access may be unavailable or rate-limited; never present incomplete data as complete.

## Prior project and competition
Original: https://github.com/michelerizzato81/midas-treasury-sentinel (README reports 187 tests and historical authenticated Solana checks; those are not this prototype's tests).
Target: https://www.risein.com/programs/stellar-hacks-full-orbit — registration and event end listed as 29 Dec 2026. $10,000 in XLM to ten projects. Confirm specific submission eligibility, deadline time and rules on official registration before entering. No registration or submission made.

## Next milestones (proposed)
1. Live public testnet read and independent test fixture with payment/memo/issuer evidence.
2. Treasury policy engine for explicitly configured reserves, invoice coverage and evidence freshness; no invented price or balance; no automatic execution.
3. Review queue with deterministic reasons, human-approved proposals, reproducible scenario tests. Optional local language-model routing only to read-only report tools.
4. Distinct testnet-only demo (two-minute English pitch), new repository with deployment and CI, screenshots, attribution and clear disclosure of prior MIDAS work.
5. Confirm rules and submit only after live proof and review.
