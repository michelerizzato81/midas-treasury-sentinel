"""Supplemental temporal evidence gate for the existing read-only portfolio agent.

The gate accepts normalized observations supplied by the caller, not network
requests. The source-health watermark is separate from the last complete
portfolio and its economic event anchors. Use a new gate state when changing
scope. All public demonstrations must be synthetic.
"""
from copy import deepcopy
from decimal import Decimal
import portfolio as p

VERSION = "1.0"
RETAINED = ("last_good", "anchor", "position_anchors", "active_flags")

class RejectedEvidence(ValueError):
    pass

def initial(config, mode="synthetic"):
    if mode not in ("synthetic", "live"):
        raise ValueError("Invalid mode")
    return {"gate_version": VERSION, "mode": mode, "scope": p.identity(config),
            "agent": p.initial(config), "watermark": None,
            "quote_watermarks": {}, "slot_rows": {}}

def check_scope(state, config):
    if (state["gate_version"] != VERSION or state["scope"] != p.identity(config)
            or state["agent"]["scope"] != p.identity(config)):
        raise ValueError("Incompatible gate scope")

def reject(state, config, category):
    agent, report = p.failure(state["agent"], config, category)
    report["gate"] = {"status": "rejected", "category": category,
                      "last_seen": deepcopy(state["watermark"])}
    return {**state, "agent": agent}, report

def unavailable(state, config):
    """Explicit source failure. Does not fabricate or advance a watermark."""
    check_scope(state, config)
    return reject(state, config, "source_unavailable")

def advance(state, config, observation, *, received_at):
    """Validate a normalized observation against a caller-supplied receipt clock.

    The receipt clock must be trusted by the caller, in integer Unix seconds.
    Synthetic tests provide a simulated clock. No live collection is done here.
    """
    check_scope(state, config)
    if type(received_at) is not int or received_at < 0:
        raise ValueError("Invalid receipt clock")
    x = deepcopy(observation)
    try:
        if x["mode"] != state["mode"]:
            raise RejectedEvidence("mode_mismatch")
        p.validate(x, config, state["agent"]["last_good"])
        if not 0 <= received_at-x["observed_at"] <= 60:
            raise RejectedEvidence("observation_age")
        old = state["watermark"]
        if old is not None:
            if x["slot"] < old["slot"]:
                raise RejectedEvidence("slot_below_watermark")
            if x["observed_at"] <= old["observed_at"]:
                raise RejectedEvidence("observation_not_new")
            if x["balance_at"] < old["balance_at"]:
                raise RejectedEvidence("balance_clock_regressed")
            if received_at < old["received_at"]:
                raise RejectedEvidence("receipt_clock_regressed")
        same = old is not None and x["slot"] == old["slot"]
        rows = deepcopy(state["slot_rows"]) if same else {}
        for address, row in x["rows"].items():
            if row["status"] != "observed":
                continue
            if address in rows and row != rows[address]:
                raise RejectedEvidence("same_slot_account_conflict")
            rows[address] = deepcopy(row)
        quotes = deepcopy(state["quote_watermarks"])
        for asset, quote in x["prices"].items():
            if quote is None:
                continue
            prior = quotes.get(asset)
            if prior and (quote["at"] < prior["at"] or (
                    quote["at"] == prior["at"] and Decimal(quote["usd"]) != Decimal(prior["usd"]))):
                raise RejectedEvidence("quote_below_or_conflicts_with_watermark")
            quotes[asset] = deepcopy(quote)
        # Only a successfully validated core observation may move the
        # source watermark. Incomplete evidence leaves economic anchors intact.
        agent, report = p.step(state["agent"], config, x)
    except RejectedEvidence as err:
        return reject(state, config, str(err))
    except (ValueError, KeyError, TypeError, ArithmeticError, AttributeError):
        return reject(state, config, "invalid_normalized_observation")
    watermark = {k: x[k] for k in ("slot", "observed_at", "balance_at")}
    watermark["received_at"] = received_at
    report["gate"] = {"status": "accepted_complete" if report["valuation_complete"]
                      else "accepted_incomplete", "last_seen": deepcopy(watermark)}
    return {**state, "agent": agent, "watermark": watermark,
            "quote_watermarks": quotes, "slot_rows": rows}, report
