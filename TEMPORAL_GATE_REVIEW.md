# Treasury Sentinel — Temporal Evidence Gate

## Reproduce the failure and the improvement

Run `python3 review_temporal_gate.py --demo`. Both agents receive the same seven synthetic events. The original engine accepts a complete slot-102 observation after an incomplete slot-103 observation, and accepts an exact replay after a transport failure. The optional gate remains in BACKOFF in both cases; only newer coherent observations trigger recovery.

## Integration contract

```python
import evidence_gate
import portfolio

config = portfolio.demo_config()
state = evidence_gate.initial(config, mode="synthetic")
observation = portfolio.fixture(config, 100)
state, report = evidence_gate.advance(
    state, config, observation,
    received_at=observation["observed_at"],
)
```

The example is synthetic. For an explicitly authorized integration, the caller must supply a trusted receipt clock, normalized observations from the existing authorized collection path and a gate state scoped to the unchanged watchlist. Use `unavailable(state, config)` for a source failure. A caller must persist the gate and economic state together if continuity across process restarts is required. The wrapper does not change the existing live CLI, fetch data, authorize credentials, establish new API limits or schedule requests. The existing gateway limits and authorization expiry still apply.

The watermark advances on a valid complete or incomplete observation; neither incomplete nor rejected evidence advances the economic anchors. Validated quote timestamps and observed same-slot rows are retained separately. Exact replay, slot regressions and inconsistent source evidence cannot produce recovery. Conservative rejection can delay recovery after a local clock adjustment or genuine source disagreement; it is not cryptographic freshness proof.

## Reproducible verification

Run the standard-library-only unit tests, the synthetic side-by-side replay, and the exhaustive stress audit from a clean checkout. 108 unit tests (85 original + 23 supplemental); 3,125 sequences of five events after a valid stable baseline (15,625 transitions; 196,875 state assertions); 1,000 deterministic seeded accounting pairs (29,000 assertions), for 225,875 total assertions. The arithmetic reference uses exact rational fractions, including balance/price decomposition, total valuation, eligible USDC runway, allocation and policy events. Allocation ratio tolerance: 1e-60 percentage points.

The report hashes the tested original portfolio and the core gate, stress runner and regression test source. A scalar assertion count is not a count of independent market simulations or a live robustness guarantee. The health scenarios use fixed balances and prices, and the accounting scenarios use complete observation pairs. These tests are supplemental offline evidence, not LLM evaluation, performance forecasting or evidence of production readiness. No real portfolio, network request, financial transaction or investment recommendation.
