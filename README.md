# MIDAS | Treasury Sentinel
**Release candidate v0.3 — 6 December 2026**

A read-only, stateful observation agent for a protocol operations analyst. It watches explicitly configured Solana accounts, values native SOL and classic SPL positions using CoinGecko, separates price effects from balance effects, and responds to evidence failures and treasury policy events. Its purpose is operational monitoring, not trading or investment recommendations. Built independently during the Long Tail hackathon for the AI Agents track; it is not a reskin or alternate entry of the MIDAS Solana Observatory pool catalogue.


## Counterfactual policy frontiers (9 December 2026)

**[Explore the synthetic policy-frontier dashboard](https://michelerizzato81.github.io/midas-treasury-sentinel/docs/counterfactual.html)**. After an accepted complete temporal-gate observation, the optional local analysis computes exact rational one-variable boundaries for reserve runway and per-asset concentration; it distinguishes equality from strict breach, calculates minimum eligible aggregate atomic units and the first breaching concentration quantity, and models exclusion of each currently eligible reserve without subtracting it from marked portfolio value. The USDC reference-deviation policy remains separate. Twenty-five explicit joint price scenarios are included when USDC and other assets are scoped. Missing or rejected evidence produces no current economic frontiers.

The synthetic baseline uses 20,000 USDC at USD 1, monthly expenditure of USD 2,000 and a six-month minimum runway: USD 8,000 reserve margin and USD 0.60 per USDC at equality, holding balance and expenditure fixed. These are mathematical policy sensitivities, **not executable prices, predictions, probabilities, trading advice, actual treasury coverage or transfer instructions**. Exact values are serialized as rational strings; the browser display rounds them.

```sh
python3 counterfactual.py --demo
python3 guarded_trace.py --demo --counterfactual
python3 render_counterfactual.py
python3 -m unittest discover -v
```

[Reproduced synthetic report](COUNTERFACTUAL_DEMO.json). 187 tests passed (166 existing + 21 new), including 256 seeded exact raw-unit boundary cases, 25 joint-price scenarios compared against the original Decimal policy engine, reserve eligibility restrictions, equality and zero-exposure edge cases, report/observation mismatch rejection and missing evidence. The two demo commands yield identical structured data (JSON key ordering differs). Previous guarded, stress and mission-memory reports and generated mission pages remain reproducible.

For separately authorized private reviews using the existing approved gateway, add `--counterfactual` to the explicit `--live --mission` invocation below; the same private-output requirements and existing provider budget apply. It can also accompany the optional existing mission journal. This is derived local analysis of the current accepted report, not a new journal event or a new acquisition. It does not change observation count, policy cadence, gate state, source watermarks or the three-observation/300-second limits and local cutoff. No newly executed live review, market request or LLM action.

## Mission Memory — cross-session persistence (9 December 2026)

**[Explore the cross-session synthetic timeline](https://michelerizzato81.github.io/midas-treasury-sentinel/docs/mission-memory.html)**. The optional private SQLite journal stores each normalized observation, receipt clock, provider-stop flag, deterministic mission decision and gate/mission checkpoint digest in an atomic hash-linked entry. On reopening, it replays the journal against the same configuration, evidence mode and engine source hashes. Open incidents, evidence watermarks, economic anchors and the next eligible observation time survive restart. An early restart cannot erase the prior backoff. An exclusive cooperative local-file lease prevents overlapping journal sessions. Each committed transition survives process termination; a failed write stops the run, rather than triggering another provider call.

The synthetic demo contains seven committed decisions in three separate sessions, an early restart blocked before source access, rejection of a regressed slot after reopening, a suspended incident resumed on fresh evidence, and its later resolution. The final stored state describes the last committed observation, not the current market. Only committed records can be reconstructed; this is not exactly-once acquisition across a crash before commit.

```sh
python3 mission_memory.py --demo
python3 render_memory_review.py
python3 -m unittest discover -v
```

[Reproduced synthetic report](MEMORY_DEMO.json). 166 tests passed (138 existing + 28 new), including restart, replay, crash after commit, concurrent lease refusal, write rollback, private-file checks, capacity limit, scope mismatch, corrupted record and independent-head mismatch. Original guarded/stress/mission reports remain reproducible. All new observations were synthetic or injected test data.

Optional live-compatible integration, only with the **existing approved private gateway and its existing cumulative provider ledger**, in an operator-owned 0700 directory:

```sh
python3 mission_memory.py --init-live --memory /path/to/private-output/mission.sqlite
python3 guarded_trace.py --live --mission --memory /path/to/private-output/mission.sqlite --expected-head PREVIOUS_RETAINED_HEAD --gateway-socket /path/to/private-state/gateway.sock --cycles 3 --output /path/to/private-output/new-report.json
python3 mission_memory.py --verify-live --memory /path/to/private-output/mission.sqlite --expected-head LATEST_RETAINED_HEAD
```

Initialization and verification do not access providers. Create the journal once; use the same file for subsequent sessions. The optional expected-head argument compares the exact last independently retained digest (including the genesis digest on first use). Retain the latest committed digest separately after each successful run. If it differs, investigate; do not silently reset the journal. Live mission stdout remains aggregate only; the journal and detailed output are private. The journal is limited to 256 committed entries and local trusted storage. At capacity, collection stops; there is no automatic rollover or deletion. A changed scope, mode or engine requires an explicit reviewed migration, not an automatic reset. The hash chain checks internal consistency, not provider authenticity or external attestation; detecting tail rollback requires a separately retained head. A party controlling both the journal and anchor can rewrite them. The file lease assumes one trusted local directory, not a shared filesystem. Clock validity remains the operator's responsibility.

This extension does not create another provider quota ledger, extend permissions, change the existing per-run three-observation/300-second limits or the local cutoff of 31 December 2026, 00:00 in Italy. No scheduled service, automatic financial action, new live provider run or LLM execution. The optional path was tested using injected sources only.

## Mission Review — goal-driven operational agent (9 December 2026)

**[Explore the interactive mission replay](https://michelerizzato81.github.io/midas-treasury-sentinel/docs/mission-review.html)**. The deterministic agent maintains policy incident state within a bounded review, distinguishes core WATCH (no new event) from an unresolved breach, marks incidents unknown on incomplete/rejected evidence, resumes them after fresh evidence, and verifies resolution on a complete observation. It prioritizes and executes up to six additional local report tools per cycle, retains exact structured results and their SHA-256 identifiers, and exposes tools not executed within the budget. The next cycle recomputes priorities; there is no promised deferred job; cross-run incident persistence is available only through the optional Mission Memory journal above.

The eight-cycle synthetic replay demonstrates an operating-runway breach, a persistent WATCH, missing price, rejected regressed slot, evidence recovery without false policy resolution, a restricted reserve account and eventual policy recovery. It executes 32 mission tool calls and shows four not executed within the per-cycle budget. Underlying observation count, policy cadence, source watermarks and backoff remain unchanged. No LLM-generated decision, new provider request, wallet, trade or financial recommendation.

```sh
python3 mission_review.py --demo
python3 guarded_trace.py --demo --mission
python3 render_mission_review.py
python3 -m unittest discover -v
node test_mission_browser.mjs
```

138 offline tests passed (120 existing + 18 new). The two earlier guarded/stress reports reproduce byte-for-byte. The [synthetic summary](MISSION_REVIEW_SUMMARY.json) is generated from the actual runner, and [browser audit](MISSION_BROWSER_AUDIT.json) records 342 checks across measured desktop/mobile viewports with all tool results inspected, no horizontal overflow and no external HTTP requests. Browser test requires Node.js 24 and Chrome; set CHROME_BIN for a different installed Chrome path. Complete Python suite requires Python 3.10+.

For a separate explicitly authorized review with the **existing approved private gateway and cumulative ledger**, the optional mission path is:

```sh
python3 guarded_trace.py --live --mission --gateway-socket /path/to/private-state/gateway.sock --cycles 3 --output /path/to/private-output/new-mission-report.json
```

The existing operator-owned output directory must be private (0700); the new report is created exclusively with 0600 permissions. Stdout is aggregate only in this mode. Full mission evidence can contain real scoped data and must remain private unless independently authorized for redistribution. The three-observation/300-second review limits and local cutoff (31 December 2026, 00:00 in Italy) remain unchanged. No additional permission, new provider scope or budget, key handling, or recurring job. The live-compatible mission path passed injected-transport tests, **not a new live provider run**. Hashes identify serialized records, not external source authenticity. The existing recorded live reviews and separate language-model experiments remain distinct evidence.

## Temporal Evidence Gate — supplemental review (9 December 2026)

### Opt-in guarded operational review

The supplemental `guarded_trace.py` connects the temporal gate to the existing bounded gateway/RPC review path. The original CLI and previous live evidence remain unchanged.

```sh
python3 guarded_trace.py --demo
python3 -m unittest discover -v
```

120 tests passed on 9 December (108 existing + 12 integration tests). The recorded synthetic replay is in [GUARDED_TRACE_DEMO.json](GUARDED_TRACE_DEMO.json). The injected-transport tests verify the minimum slot after incomplete evidence, refusal of regression, conservative backoff, no automatic retry after gateway failure, and cutoff/time/cycle limits. The earlier stress report remains byte-for-byte reproducible.

For an independently authorized review, the same private gateway and cumulative ledger must already be running:

```sh
python3 guarded_trace.py --live --gateway-socket /path/to/private-state/gateway.sock --cycles 3
```

No more than three live observations or 300 seconds of review budget; no additional provider scope or credentials. The local cutoff is inherited from the gateway (31 December 2026, 00:00 in Italy). The guarded collector requests the most recent validated slot, including incomplete valuations. When a quote request raises an exception, valid normalized balance evidence can be retained as incomplete and the review stops without another provider attempt. No production service or recurring schedule is installed. This new live-capable path has been tested with injected sources, **not newly executed against the live provider**. Earlier authenticated cycles remain evidence for the original path only.


**[Updated 64-second demonstration on X](https://x.com/michelerizzato_/status/2130581773801144376)** — edited captures of the actual public browser demonstrations and reproducible synthetic audit results. Earlier live evidence is identified separately; not a continuous screen recording or a new live test. The local Full HD source video was decoded in full before upload.

The original economic engine and live CLI remain unchanged. This optional normalized-observation wrapper independently tracks the latest validated source evidence, even when the valuation is incomplete, without advancing the last complete portfolio or economic anchors.

A reproduced limitation of the original engine: after a complete observation at slot 100 and an incomplete observation at slot 103, an observation at slot 102 could trigger a recovery. The gate rejects that regression. It also rejects exact observation replay after an outage, conflicting same-slot account evidence, regressed or conflicting quote timestamps and observations outside the receipt-clock age bound. It preserves BACKOFF and waits for a new valid observation. This is conservative evidence handling, not a proof of provider authenticity or consensus health.

- [Synthetic side-by-side browser review](https://michelerizzato81.github.io/midas-treasury-sentinel/docs/temporal-gate.html)
- [Method, integration and limitations](TEMPORAL_GATE_REVIEW.md)
- [Machine-readable stress report](STRESS_EVIDENCE_GATE.json) · [reproduced timeline](TEMPORAL_GATE_DEMO.json)

```sh
python3 -m unittest discover -v
python3 review_temporal_gate.py --demo
python3 stress_evidence_gate.py
```

Recorded on 9 December: 108 tests passed (85 original plus 23 supplemental). The offline audit enumerated 3,125 five-event sequences (15,625 transitions) after a stable baseline, and independently checked 1,000 two-observation accounting cases using exact Fraction arithmetic. All 225,875 scalar/state checks passed. These are aggregate assertion counts, not unique unit tests, real portfolios or live market performance. No provider request, wallet, trade, transaction or new LLM test was performed. The earlier live observations and separate structured-router evaluation remain distinct evidence.


## Public demonstration

- [Interactive browser demo](https://michelerizzato81.github.io/midas-treasury-sentinel/docs/) — synthetic scenarios, no API key needed.
- [51-second demo video on X](https://x.com/michelerizzato_/status/2129658044153798914)
- [Direct MP4](https://michelerizzato81.github.io/midas-treasury-sentinel/video/MIDAS_Treasury_Sentinel_Demo.mp4) — directly hosted MP4.

## Quick start

Python 3.10+ on Linux or macOS for the complete gateway-compatible suite; no third-party packages required.

    python3 -m unittest -v
    python3 portfolio.py --demo > portfolio_demo.json
    python3 render_portfolio.py
    python3 ask.py --report portfolio_demo.json --step 1 --tool runway
    python3 ask.py --report portfolio_demo.json --step 1 --tool allocation

Open docs/index.html in your browser. The four demo steps are generated from the actual engine with synthetic balances and synthetic prices. They do not represent a real treasury. No network request or API key is required for this demonstration.

## Live run

Supply your own authorized CoinGecko Analyst key in the process environment. The included .env.example is an empty placeholder; it is not automatically loaded. Never commit credentials or post them in chat, screenshots, or videos. Confirm that your access terms cover this project before any live run.

    python3 portfolio.py --config portfolio.example.json --rpc-check
    python3 portfolio.py --config portfolio.example.json --state private_state/portfolio.json --report private_output/latest.json --cycles 1

The first command performs a Solana-only adapter check and does not request CoinGecko data. The second requires authorized API access. A bounded run supports 1–20 observations and selects the interval autonomously. A changed configuration requires a fresh state file. No background service or scheduler is installed. No subscriptions, renewal, purchases or financial actions are authorized by the software.

The example watchlist contains two documented Marinade public accounts: a reserve SOL PDA and a treasury mSOL token account. They are distinct protocol accounts, not a consolidated treasury. Their price and balance values are not included in the repository. The optional expenditure assumption is intentionally unset for this real watchlist; runway is not inferred from blockchain data.

For a separate optional one-shot private diagnostic, run `python3 public_api_check.py`. This uses the documented public keyless endpoint, which may be throttled or unavailable, and prints aggregate validation counts only. No recurring keyless polling or commercial rights are implied. It does not substitute for the Analyst test. The script reproduces the diagnostic procedure used for the recorded aggregate result.

## How CoinGecko API is used

- Pro /simple/price supplies SOL/USD and its source update timestamp.
- Pro /simple/token_price/solana supplies mint-address-specific prices, not ticker matches. The returned source timestamp is validated for each asset.
- A missing or invalid quote makes the portfolio valuation incomplete, rather than silently assigning a zero price. An incomplete valuation cannot advance the accepted complete-state anchor.
- USDC is valued at the observed quote, not hardcoded to one dollar. A price deviation over 2% from the reference dollar value creates an inspection event, not a claim about redemption or solvency.

Data provided by [CoinGecko API](https://www.coingecko.com/en/api). Synthetic examples are explicitly labeled. Real market data should remain private unless redistribution is permitted by the relevant terms.

## How Solana is used

A single getMultipleAccounts request at finalized commitment retrieves native lamports and parsed classic SPL token accounts at the same context slot. Token amounts use the integer raw amount and validated decimals, not floating-point UI amounts. The engine rejects unexpected mints, invalid account types, invalid amounts, wrong expected token authority, and duplicate accounts. Token-2022 and wrapped SOL are deliberately unsupported; this prevents unsupported extension semantics and accidental wrapped/native double-counting.

The account scope is explicit: up to 20 configured accounts, not owner discovery or full protocol coverage. Missing accounts differ from observed zero balances. Frozen and delegated positions may have an indicative market value but are excluded from eligible runway. No wallet access, private keys, signing, custody, trades or transactions.

Sources:
- https://docs.coingecko.com/reference/simple-price
- https://docs.coingecko.com/reference/simple-token-price
- https://solana.com/docs/rpc/http/getmultipleaccounts
- https://docs.marinade.finance/developers/contract-addresses/
- https://developers.circle.com/stablecoins/usdc-contract-addresses
- https://github.com/solana-foundation/solana-dev-skill/blob/main/skills/solana-dev/references/tokens.md

## Decision loop

- BASELINE establishes a complete observation.
- WATCH continues normal monitoring (120 seconds by default).
- INVESTIGATE raises an event on accumulated balance/price/portfolio drift, account metadata changes, threshold crossings, or source recovery (60 seconds by default).
- BACKOFF preserves the previous complete observation and increases the interval on consecutive source failures (up to 900 seconds by default).

Prices and quantities are represented as Decimal values. For comparable observations, the two-point change in value is separated into:

    V1 - V0 = (B1 - B0) * P0 + B1 * (P1 - P0)

The first term is a net balance effect, not transaction attribution. The second term is a price effect. Repeated persistent conditions are distinguished from new events. Portfolio concentration is shown only when the configured scope has complete valuation.

The indicative runway equals the value of explicitly eligible, initialized, undelegated canonical USDC accounts divided by an operator-configured monthly USD expense. Eligibility requires an expected token authority. It is not a forecast of spending, liquidity, redemption or control. Price, risk thresholds and expenses are independent input parameters. The defaults are example policy choices, not financial recommendations.

## Grounded agent queries

    python3 ask.py --report portfolio_demo.json --step 1 --tool alerts
    python3 ask.py --report portfolio_demo.json --step 1 --tool evidence
    python3 ask.py --report portfolio_demo.json --step 1 --tool account --account "Synthetic operating USDC"

An optional already-installed local Ollama model routes natural-language questions to allow-listed, read-only report tools:

    python3 ask.py --report portfolio_demo.json --step 1 --question "How much runway remains?" --model YOUR_LOCAL_MODEL

The model sees only the question and tool schema; numeric answers are extracted from the report, not generated by the model. The autonomous decision loop does not depend on an LLM. No model is downloaded and no paid AI endpoint is invoked. Model routing has mock tests, not a completed real-model integration test.

## Validation, limitations and build window

- 79 automated tests passed on EFESTO on 6 December 2026, including the native-SOL engine, multi-asset accounting, invalid/missing evidence and query routing.
- Independent live Solana RPC adapter check: two documented accounts observed at finalized slot 478277110 (18:08:21 UTC), including an mSOL SPL account whose configured decimals matched the parsed response. See RPC_TEST_SUMMARY.json for aggregate evidence only.
- One-time live combined diagnostic on 6 December 2026: public keyless CoinGecko SOL/USD and mSOL mint-specific quotes were valid and fresh, and two Solana accounts were observed at finalized slot 478293599. The portfolio engine produced a complete valuation. See PUBLIC_API_TEST_SUMMARY.json. This verifies the public-data diagnostic, NOT the authenticated Analyst endpoint. The authenticated shared-gateway engine path was subsequently tested on 7 December; see the dated evidence below. No real market values are published.
- The four-step interactive browser demo is generated from the engine output. Three states (baseline, anomaly and missing price) were rendered and checked in Chrome on macOS; see the screenshots and BROWSER_TEST_SUMMARY.json. A 51-second captioned demo MP4 has been generated from these actual browser screenshots and decoded successfully. The MP4 is now publicly hosted; see the public demonstration links and VIDEO_TEST_SUMMARY.json. The same demonstration was published on X; see the public demonstration links.
- No complete treasury NAV, debt, staking or LP look-through; indicative mark-to-market values only. Native lamports may contain program-controlled or rent-restricted funds.
- Built from 6 December 2026. AI-assisted implementation. Submitted to the Long Tail AI Agents track on 6 December 2026. Judging pending. Receipt of the entry does not establish eligibility, selection or a prize.


## Screenshots

All screenshots show synthetic scenarios rendered by the working demo.

![Baseline](screenshots/step-0.png)

![Anomaly](screenshots/step-1.png)

![Incomplete evidence](screenshots/step-2.png)


## Post-submission authenticated evidence — 7 December 2026

The existing engine received live authenticated gateway data and finalized Solana RPC evidence: 2/2 accounts, 2/2 fresh valid quotes, finalized slot 478643759, complete valuation. See AUTHENTICATED_GATEWAY_TEST_20261207.json. The monitoring decision was INVESTIGATE, an operational inspection event, not an investment recommendation. No actual balances or prices are published. A separate experimental local Ollama routing evaluation was performed; the published optional router is not claimed to have passed that evaluation. The deterministic agent remains the verified path. No change to the original contest form.


## Reviewer quick start — autonomous evidence trace (7 December 2026)

This additive review tool leaves the original v0.3 portfolio engine and submitted entry intact. Run from a clean checkout with Python 3.10+ and the standard library:

```sh
python3 -m unittest -v
python3 agent_trace.py --demo
```

All 85 unit tests passed (79 original and six new). The offline seven-observation sequence reproduces BASELINE → INVESTIGATE → WATCH → BACKOFF → BACKOFF → INVESTIGATE → WATCH. Time is simulated in this scenario: the next interval is the actual engine decision, not a real elapsed wait. Both an incomplete valuation and a simulated source error preserve the last valid state and evidence anchors. See SYNTHETIC_AGENT_TRACE.json.

For the bounded live review, use an independently authorized CoinGecko key stored in a mode-0600 file owned by the operator. Run one private gateway, not separate gateways sharing the same credential. If an approved local MIDAS gateway is already running, reuse its socket and cumulative ledger.

Terminal 1:

```sh
python3 backend/run_gateway.py --authorized-key-file /path/to/private-key --state-dir /path/to/private-state --confirm-authorized
```

Terminal 2:

```sh
python3 agent_trace.py --live --gateway-socket /path/to/private-state/gateway.sock --cycles 3
```

The reviewer command fixes the public example watchlist, limits execution to three observations, and uses an explicitly shortened review policy (30-second investigation interval, 60-second normal interval, 120-second maximum backoff). The original example configuration remains unchanged. The source adapter performs finalized read-only getMultipleAccounts and uses the private gateway for exact-asset fresh prices. The deterministic read-only summary, events, evidence and allocation outputs are compared with the source report; the value decomposition is checked exactly. Raw balances, addresses from the observations and market prices are not included in the aggregate trace. Data by CoinGecko API.

**Recorded real result:** all three authenticated observations on 7 December 2026 succeeded. A concentration-policy event produced INVESTIGATE, followed by WATCH and WATCH with no new event. The agent waited 30 seconds, then 60 seconds, as selected by its policy. Three finalized slots advanced from 478689462 to 478689606 to 478689894. Each observation had two observed accounts and two valid fresh prices. Six new CoinGecko requests were made; the bounded gateway stopped. See LIVE_AGENT_TRACE.json. Results vary with live evidence; no forced live anomalies or manufactured failures are claimed. No live failure occurred in this run; preservation under failure is tested separately in the synthetic replay. The model routes are optional and experimental; the trace exercises the deterministic report tools, not an LLM. No investment recommendation or transaction. This is post-submission supporting evidence, not a new contest entry.
