#!/usr/bin/env python3
"""One-shot private diagnostic using the public keyless API; no Analyst test."""
import argparse
import datetime
import json
import pathlib
import time
import urllib.parse
import urllib.error
import portfolio as p
import sentinel as core

def diagnostic(c, fetch=core.request_json, clock=time.time):
    # No key, automatic retries, recurring polling or retained market values.
    b = p.rpc_balances(c, fetch=fetch, clock=clock)
    q = {"vs_currencies": "usd", "include_last_updated_at": "true", "precision": "full"}
    public = "https://api.coingecko.com/api/v3"
    assets = sorted({s["asset"] for s in c["accounts"]})
    raw = {}
    if "SOL" in assets:
        raw["SOL"] = fetch(public + "/simple/price?" + urllib.parse.urlencode({**q, "ids": "solana"})).get("solana")
    tokens = [a for a in assets if a != "SOL"]
    if tokens:
        data = fetch(public + "/simple/token_price/solana?" + urllib.parse.urlencode({**q, "contract_addresses": ",".join(tokens)}))
        raw.update({a: data.get(a) for a in tokens})
    now = int(clock())
    prices = {a: p.price_point(raw.get(a), now) for a in assets}
    x = {"mode": "live", **b, "observed_at": now, "prices": prices}
    _, report = p.step(p.initial(c), c, x)
    return {
        "mode": "live_public_keyless_diagnostic",
        "checked_utc": datetime.datetime.fromtimestamp(now, datetime.timezone.utc).isoformat(),
        "coingecko_access": "public_keyless_not_analyst",
        "solana_finalized_slot": b["slot"],
        "accounts_requested": len(c["accounts"]),
        "accounts_observed": sum(r["status"] == "observed" for r in b["rows"].values()),
        "assets_with_valid_fresh_prices": sum(v is not None for v in prices.values()),
        "assets_requested": len(prices),
        "valuation_complete": report["valuation_complete"],
        "decision": report["decision"],
        "analyst_verified": False
    }

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=pathlib.Path, default=pathlib.Path("portfolio.example.json"))
    a = parser.parse_args()
    try:
        summary = diagnostic(p.cfg(json.loads(a.config.read_text())))
        print(json.dumps(summary, indent=2))
        return 0 if summary["valuation_complete"] else 2
    except urllib.error.HTTPError as e:
        print("Public endpoint declined request, HTTP", e.code, "- no retry.")
        return 2
    except Exception as e:
        print("Diagnostic unavailable:", type(e).__name__)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
