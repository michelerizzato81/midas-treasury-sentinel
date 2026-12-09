#!/usr/bin/env python3
"""Exact, conditional policy frontiers from a complete temporal-gate report.

No collection, forecasting, optimization, transaction, or advice. All price
and availability changes are hypothetical and hold unspecified inputs fixed.
A report is trusted only as the local gate output; no source authentication.
"""
from collections import defaultdict
from copy import deepcopy
from fractions import Fraction as F
import argparse
import hashlib
import json
import portfolio as p
import mission_review as mission

VERSION="midas.treasury.counterfactual.v1"
VOLATILE_FACTORS=("1","0.9","0.75","0.5","0.25")
USDC_FACTORS=("1","0.99","0.98","0.95","0.6")

def fstr(x):
    return str(x.numerator) if x.denominator==1 else str(x)

def ceil(x):
    return -(-x.numerator//x.denominator)

def floor(x):
    return x.numerator//x.denominator

def amount_raw(spec,row):
    return int(row["raw"])

def snapshot(config,x):
    p.validate(x,config)
    if any(v is None for v in x["prices"].values()) or any(r["status"]!="observed" for r in x["rows"].values()):
        raise ValueError("Complete evidence required")
    price={a:F(v["usd"]) for a,v in x["prices"].items()}
    quantities=defaultdict(F)
    atomic=defaultdict(int)
    decimals={}
    counts=defaultdict(int)
    eligible=[]
    for s in config["accounts"]:
        row=x["rows"][s["address"]];a=s["asset"];n=amount_raw(s,row)
        quantities[a]+=F(n,10**s["decimals"])
        atomic[a]+=n;decimals[a]=s["decimals"];counts[a]+=1
        if s["runway_eligible"]:
            eligible.append({"label":s["label"],"raw":n,
                             "accessible":row["state"]=="initialized" and not row["delegated"]})
    return dict(price=price,quantities=dict(quantities),atomic=dict(atomic),decimals=decimals,counts=dict(counts),eligible=eligible)

def evaluate(data,config,price_factors=None,restricted=()):
    """Exact static revaluation. Restricted labels remove eligibility, not NAV."""
    factors=price_factors or {}
    if set(factors)-set(data["price"]):raise ValueError("Unknown asset")
    multipliers={a:F(factors.get(a,1)) for a in data["price"]}
    if any(not 0<x<=10 for x in multipliers.values()):raise ValueError("Unsupported shock")
    if set(restricted)-{r["label"] for r in data["eligible"]}:raise ValueError("Unknown reserve")
    prices={a:v*multipliers[a] for a,v in data["price"].items()}
    values={a:data["quantities"][a]*v for a,v in prices.items()}
    total=sum(values.values(),F(0))
    shares={a:v/total if total else None for a,v in values.items()}
    limit=F(config["max_asset_percent"])/100
    breaches=sorted(a for a,s in shares.items() if s is not None and s>limit)
    reserve_raw=sum(r["raw"] for r in data["eligible"] if r["accessible"] and r["label"] not in restricted)
    reserve=F(reserve_raw,10**6)*prices.get(p.USDC,F(0))
    budget=config["monthly_expense_usd"]
    runway=(reserve/F(budget) if budget is not None and data["eligible"] else None)
    threshold=F(config["minimum_runway_months"])
    peg=abs(prices[p.USDC]-1)>F(1,50) if p.USDC in prices else None
    return {"prices":prices,"values":values,"total":total,"shares":shares,"concentration_breaches":breaches,
            "eligible_raw":reserve_raw,"reserve":reserve,"runway":runway,
            "runway_breach":None if runway is None else runway<threshold,
            "usdc_deviation":peg}

def concentration_frontiers(data,config,base):
    t=F(config["max_asset_percent"])/100
    output=[]
    for a in sorted(data["price"]):
        q=data["quantities"][a];v=base["values"][a];other=base["total"]-v
        share=base["shares"][a]
        row={"asset":a,"share_percent_exact":None if share is None else fstr(100*share),
             "breached":a in base["concentration_breaches"],"threshold_percent":config["max_asset_percent"],
             "price_usd":fstr(data["price"][a]),"aggregate_raw":str(data["atomic"][a]),
             "price_at_equality_usd_exact":None,"first_breaching_raw":None,"price_change_to_equality_percent_exact":None,
             "other_assets_value_at_equality_usd_exact":None,
             "note":"Strictly greater than threshold is a breach."}
        if not base["total"]:
            row["status"]="undefined_zero_total"
        elif t==1:
            row["status"]="limit_100_percent"
        elif not q:
            row["status"]="zero_quantity_no_price_only_breach"
            if other>0:
                vcrit=t*other/(1-t)
                row["first_breaching_raw"]=str(floor(vcrit/data["price"][a]*10**data["decimals"][a])+1)
        elif not other:
            row["status"]="only_positive_asset_already_breached"
        else:
            critical=t*other/(1-t)
            price=critical/q
            row.update(status="finite_boundary",price_at_equality_usd_exact=fstr(price),
                       first_breaching_raw=str(floor(critical/data["price"][a]*10**data["decimals"][a])+1),
                       price_change_to_equality_percent_exact=fstr(100*(price/data["price"][a]-1)),
                       other_assets_value_at_equality_usd_exact=fstr(v*(1-t)/t))
        if row["first_breaching_raw"] is not None:
            row["raw_boundary_within_aggregate_u64_capacity"]=int(row["first_breaching_raw"])<=data["counts"][a]*p.U64
        else:row["raw_boundary_within_aggregate_u64_capacity"]=None
        output.append(row)
    return output

def runway_frontier(data,config,base):
    if base["runway"] is None:
        return {"status":"not_configured","minimum_months":config["minimum_runway_months"]}
    budget=F(config["monthly_expense_usd"])
    target=budget*F(config["minimum_runway_months"])
    price=data["price"][p.USDC]
    raw=base["eligible_raw"]
    need=ceil(target/price*10**6)
    row={"status":"below_policy" if base["runway_breach"] else "within_policy",
         "minimum_months":config["minimum_runway_months"],"required_reserve_usd_exact":fstr(target),
         "eligible_value_usd_exact":fstr(base["reserve"]),"runway_months_exact":fstr(base["runway"]),
         "eligible_raw":str(raw),"minimum_eligible_raw_at_current_price":str(need),
         "margin_usd_exact":fstr(base["reserve"]-target),
         "minimum_raw_loss_to_breach":str(raw-need+1) if raw>=need else None,
         "critical_price_usd_exact":fstr(target/F(raw,10**6)) if raw else None,
         "price_change_to_equality_percent_exact":fstr(100*(target/F(raw,10**6)/price-1)) if raw else None,
         "note":"Strictly below target is a breach; raw loss is a mathematical threshold, not an instruction to transfer.",
         "single_reserve_restrictions":[]}
    for r in data["eligible"]:
        if not r["accessible"]:
            row["single_reserve_restrictions"].append({"account":r["label"],"status":"already_excluded"})
            continue
        result=evaluate(data,config,restricted=[r["label"]])
        row["single_reserve_restrictions"].append({"account":r["label"],"status":"hypothetical_restriction",
              "remaining_eligible_value_usd_exact":fstr(result["reserve"]),
              "runway_months_exact":fstr(result["runway"]),
              "runway_breach":result["runway_breach"]})
    return row

def analyze(config,observation,report):
    """Call only with the same accepted complete normalized observation.

    Incomplete or rejected evidence produces no current economic frontiers.
    """
    base_info={"schema":VERSION,"scope":"conditional static policy sensitivities; no forecast or trade",
               "source_mode":report.get("mode"),"report_sha256":mission.digest(report)}
    if not mission.complete_evidence(report):
        return {**base_info,"status":"unavailable","reason":"no accepted complete evidence"}
    if observation is None or observation["mode"]!=report["mode"] or report.get("evidence",{}).get("slot")!=observation["slot"] or report["evidence"].get("observed_at")!=observation["observed_at"]:
        raise ValueError("Observation/report mismatch")
    data=snapshot(config,observation)
    ref=p.report(config,observation)
    for k in ("evidence","policy","allocation","runway","total_usd","priced_subtotal_usd","valuation_complete"):
        if report.get(k)!=ref[k]:raise ValueError("Core report mismatch: "+k)
    if len(report.get("details",[]))!=len(ref["details"]):raise ValueError("Core scope mismatch")
    for actual_row,want in zip(report["details"],ref["details"]):
        if any(actual_row.get(k)!=v for k,v in want.items()):
            raise ValueError("Core account report mismatch")
    base=evaluate(data,config)
    # Check the economic reference against the core's exact finite-decimal totals.
    if F(report["total_usd"])!=base["total"]:
        raise ValueError("Core valuation mismatch")
    if base["runway"] is not None and F(report["runway"]["eligible_usdc_value_usd"])!=base["reserve"]:
        raise ValueError("Core reserve mismatch")
    actual={a["asset"] for a in report.get("alerts",[]) if a["kind"]=="concentration_limit"}
    if actual!=set(base["concentration_breaches"]):
        raise ValueError("Core concentration mismatch")
    if (base["runway_breach"] is True)!=any(a["kind"]=="runway_below_policy" for a in report.get("alerts",[])):
        raise ValueError("Core runway mismatch")
    if (base["usdc_deviation"] is True)!=any(a["kind"]=="usdc_price_deviation" for a in report.get("alerts",[])):
        raise ValueError("Core USDC deviation mismatch")
    grid=[]
    for v in (VOLATILE_FACTORS if set(data["price"])-{p.USDC} else ("1",)):
        for u in (USDC_FACTORS if p.USDC in data["price"] else ("1",)):
            factors={a:(u if a==p.USDC else v) for a in data["price"]}
            x=evaluate(data,config,factors)
            grid.append({"non_usdc_price_factor":v,"usdc_price_factor":u,
                         "total_usd_exact":fstr(x["total"]),
                         "runway_months_exact":None if x["runway"] is None else fstr(x["runway"]),
                         "runway_breach":x["runway_breach"],
                         "concentration_breaches":x["concentration_breaches"],
                         "usdc_deviation":x["usdc_deviation"]})
    peg=None
    if p.USDC in data["price"]:
        peg={"lower_inclusive":"0.98","upper_inclusive":"1.02","current_price_exact":fstr(data["price"][p.USDC]),
             "breached":base["usdc_deviation"]}
    return {**base_info,"status":"available_at_observation","source_slot":observation["slot"],
            "observed_at":observation["observed_at"],"scope_sha256":p.identity(config),
            "observation_sha256":mission.digest(observation),
            "runway":runway_frontier(data,config,base),"concentration":concentration_frontiers(data,config,base),
            "usdc_reference":peg,"joint_price_grid":grid,
            "limitations":["One-variable frontiers hold all other inputs fixed; the grid applies explicit joint price multipliers.",
                           "Reserve eligibility is a policy model, not proof of spendability or executable market liquidity.",
                           "No probabilities, future prices, market recommendations or implied transfers. Aggregate raw thresholds are not per-account transactions.",
                           "An unavailable or rejected observation yields no fresh sensitivity analysis. Exact fractions are serialized as strings."]}

def demo():
    import evidence_gate as gate
    c=p.demo_config()
    x=p.fixture(c)
    state,report=gate.advance(gate.initial(c),c,x,received_at=x["observed_at"])
    base=analyze(c,state["agent"]["last_good"],report)
    missing=p.fixture(c,101);missing["prices"][p.USDC]=None
    state,report=gate.advance(state,c,missing,received_at=missing["observed_at"])
    unavailable=analyze(c,state["agent"]["last_good"],report)
    return {"mode":"synthetic","baseline":base,"missing_evidence":unavailable}

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo",action="store_true",required=True)
    parser.parse_args()
    print(json.dumps(demo(),indent=2,sort_keys=True,allow_nan=False))
