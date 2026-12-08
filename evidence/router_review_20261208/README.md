# Supplemental structured-router review — 8 December 2026

This branch is additive. The submitted main commit `87141d196dfe5cc63cfe33bb949a46c39aafedc4` and the Superteam submission are unchanged.

## Measured comparison

- Unmodified public `ask.py`, real local Ollama `qwen2.5:1.5b`, synthetic fixture: 1/9 matching English requests. Six requests failed closed on invalid responses; two selected the wrong read-only tool.
- Supplemental `ask_review.py`, same model and synthetic fixture: 9/9 of those English requests, 9/9 Italian requests, 4/4 additional checks (22/22 total). Sixteen successful selections came directly from the model; one unresolved-account model classification was rejected. Five other selections were deterministic guards or exact-account matches.
- 13/13 local unit tests passed.

The supplemental router asks the local model for a single enumerated category, never an account or a result. Account names are resolved only against the fixture, action requests and ambiguous accounts are rejected, and an exact confirmation is bound to the report digest. Results still come from the original deterministic `ask.execute`.

## Reproduction

Use Python 3 and an already-installed local Ollama model named `qwen2.5:1.5b`. Start the service bound to 127.0.0.1:11434 with cloud features disabled (OLLAMA_NO_CLOUD=1); do not use a remote endpoint.

```sh
python3 -m unittest -v test_ask_review
python3 verify_ask_review.py
python3 ask_review.py --question "Mostrami tutti gli avvisi del rapporto."
```

The two runtime evidence files record the original comparison and the new experiment. The reproduction script repeats the tested case set. Confirmation during automated tests was simulated by the harness, not supplied by an actual human.

## Limitations

This is a synthetic-only supplemental CLI, not a production or live treasury integration. The 22 cases do not establish universal natural-language accuracy. The report may not contain a valuation or runway result; the router cannot fabricate missing evidence. No external market-data calls, wallet access, trades, transfers, or real transaction execution were used. The existing deterministic agent and submitted application remain unchanged. Authenticated CoinGecko provider use was separately tested; the Analyst plan entitlement has not been independently established.

