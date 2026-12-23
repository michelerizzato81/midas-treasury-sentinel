# Human-controlled Stellar Testnet review

The wallet formerly named Freighter is now Varial. Use a **new, separate demo-only account**, not your existing financial wallet. No real funds are required.

1. Install the browser extension on your Mac from https://varialwallet.com/ (official site).
2. Create the new account. Store its recovery phrase securely offline; never send it to MIDAS, an AI, or another person.
3. In the extension, select the account, settings, Network, Test Net. Fund it with free Testnet XLM through Varial or https://lab.stellar.org/ (Testnet Friendbot). Do not buy XLM.
4. Share only the public address starting with G. MIDAS can commission a registry with this reviewer and create a pending attestation. This does not imply consent and does not spend the reviewer's balance.
5. On explicit request, MIDAS prepares a fresh XDR with 120-second expiry, a cap of 0.1 faucet XLM fee, a single approve operation, no payment or transfer, and a commitment matching the registered synthetic evidence.
6. On Stellar Lab, choose Testnet and the transaction signer, paste that fresh XDR, and sign using the Varial extension. Before confirmation, verify the known contract, approve function, reviewer account, network and fee. Cancel if different. Send back the signed XDR for verification before submission, or submit the verified envelope on Lab with explicit authorization. A signed XDR is time-limited authorization; avoid sharing outside the intended review.
7. MIDAS checks the receipt and registry state. A signed XDR alone is **not** ledger confirmation.

Official instructions: https://developers.stellar.org/docs/build/guides/freighter/connect-testnet and https://developers.stellar.org/docs/build/guides/freighter/sign-soroban-xdrs.

## Rehearsal and setup command (developer)

The original mutual-auth constructor remains unchanged at contracts/approval. New wallet registry at contracts/wallet_registry allows operator designation of an external public reviewer without a constructor signature; designation is not consent. The reviewer's explicit approval/revocation is still required and operator cannot approve. This avoids collecting two signers just to create a pending proposal. The known new Wasm digest is pinned in wallet_review.py.

Build new registry:
```sh
cd contracts/wallet_registry
cargo +stable build --locked --target wasm32v1-none --release
cd ../..
```

With a funded *public* demo reviewer, only when ready:
```sh
python wallet_setup.py contracts/wallet_registry/target/wasm32v1-none/release/midas_wallet_registry.wasm private/human-pending.json --reviewer G_PUBLIC --prior-upload WALLET_V09_REHEARSAL.json
python wallet_review.py private/human-pending.json G_PUBLIC > private/unsigned-review.json
python wallet_review.py private/human-pending.json G_PUBLIC --package private/unsigned-review.json --signed-xdr-file private/signed.xdr
```

Create private/ first with private permissions; replace G_PUBLIC with the public Testnet address. The commissioning process generates a disposable operator solely for upload/deploy/propose and never saves its secret. The resulting proposal expires after 7200 ledgers. Re-prepare XDR when needed while pending and unexpired. Testnet resets may invalidate old Wasm uploads/instances; use a new verified upload if necessary. The human path never auto-signs or submits approval.

The separate `--rehearse` mode generates both disposable keys and funds them through Friendbot, prepares unsigned pending XDR, signs in a separate local process via stdin, verifies signature/hash, submits the approved Testnet attestation, and revokes it. It is not a real human wallet action. The verified historical rehearsal is already revoked. Never use wallet_demo_signer.py with a human wallet secret.
