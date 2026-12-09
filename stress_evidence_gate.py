#!/usr/bin/env python3
"""Deterministic offline audit of Treasury Sentinel's supplemental evidence gate."""
import hashlib
import itertools
import json
import random
from collections import Counter
from copy import deepcopy
from fractions import Fraction as F
from pathlib import Path
import evidence_gate as gate
import portfolio as p

SEED=20261209
SYMBOLS=("complete","incomplete","unavailable","replay","regression")
LENGTH=5
ACCOUNTING_CASES=1000

def health_audit():
    c=p.demo_config()
    counts=Counter()
    checks=0
    def eq(actual,expected,label):
        nonlocal checks
        if actual!=expected:
            raise AssertionError((label,actual,expected))
        checks+=1
    for sequence in itertools.product(SYMBOLS,repeat=LENGTH):
        x=p.fixture(c,100)
        state,r=gate.advance(gate.initial(c),c,x,received_at=x["observed_at"])
        eq(r["decision"],"BASELINE","initial")
        last_good=100
        seen=100
        failures=0
        latest=deepcopy(x)
        for i,symbol in enumerate(sequence,1):
            prior=deepcopy(state)
            next_slot=100+2*i
            if symbol=="complete":
                x=p.fixture(c,next_slot)
                expected_decision="INVESTIGATE" if failures else "WATCH"
                expected_events=[{"kind":"source_recovered"}] if failures else []
                failures=0
                last_good=seen=next_slot
                expected_status="accepted_complete"
                latest=deepcopy(x)
            elif symbol=="incomplete":
                x=p.fixture(c,next_slot)
                x["prices"][p.USDC]=None
                seen=next_slot
                latest=deepcopy(x)
                failures+=1
                expected_decision="BACKOFF"
                expected_status="accepted_incomplete"
            elif symbol=="replay":
                x=deepcopy(latest)
                failures+=1
                expected_decision="BACKOFF"
                expected_status="rejected"
            elif symbol=="regression":
                x=p.fixture(c,seen-1)
                failures+=1
                expected_decision="BACKOFF"
                expected_status="rejected"
            else:
                x=None
                failures+=1
                expected_decision="BACKOFF"
                expected_status="rejected"
            if x is None:
                state,r=gate.unavailable(state,c)
            else:
                state,r=gate.advance(state,c,x,received_at=x["observed_at"])
            label=(sequence,i)
            eq(r["decision"],expected_decision,label)
            eq(r["gate"]["status"],expected_status,label)
            eq(state["agent"]["last_good"]["slot"],last_good,label)
            eq(state["watermark"]["slot"],seen,label)
            eq(state["agent"]["failures"],failures,label)
            expected_wait=(min(900,120*2**min(failures,10)) if failures
                           else (60 if expected_decision=="INVESTIGATE" else 120))
            eq(r["next_seconds"],expected_wait,label)
            if expected_decision=="BACKOFF":
                eq(r.get("total_usd"),None,label)
                for k in gate.RETAINED:
                    eq(state["agent"][k],prior["agent"][k],label)
            else:
                eq(r["new_events"],expected_events,label)
                eq(r["valuation_complete"],True,label)
                eq(r["total_usd"],"36250",label)
            if expected_status=="rejected":
                for k in ("watermark","quote_watermarks","slot_rows"):
                    eq(state[k],prior[k],label)
            counts[symbol+":"+expected_decision]+=1
    return {"sequence_count":len(SYMBOLS)**LENGTH,"sequence_length":LENGTH,
            "transitions":sum(counts.values()),"checks_passed":checks,
            "transition_counts":dict(sorted(counts.items())),
            "symbols":list(SYMBOLS),
            "scope":"Stable synthetic portfolio; exhaustive five-event sequences following one valid baseline."}

def accounting_audit():
    c=p.demo_config()
    rng=random.Random(SEED)
    checks=0
    max_error=F(0)
    kinds=Counter()
    def eq(actual,expected,label):
        nonlocal checks
        if actual!=expected:raise AssertionError((label,actual,expected))
        checks+=1
    def num(value,expected,label,tolerance=F(0)):
        nonlocal max_error
        error=abs(F(value)-expected)
        max_error=max(max_error,error)
        if error>tolerance:raise AssertionError((label,str(error),str(tolerance)))
        eq(True,True,label)
    def observation(slot):
        x=p.fixture(c,slot)
        for spec in c["accounts"]:
            row=x["rows"][spec["address"]]
            # Integer raw balances plus sub-unit precision, all within u64.
            row["raw"]=str(rng.randrange(0,200000)*10**spec["decimals"]//100)
            if spec["kind"]=="spl":
                row["state"]="frozen" if rng.randrange(9)==0 else "initialized"
                row["delegated"]=rng.randrange(11)==0
        for asset,quote in x["prices"].items():
            cents=rng.randrange(1,50001) if asset!=p.USDC else rng.randrange(90,111)
            quote["usd"]=str(cents//100)+"."+str(cents%100).zfill(2)
        return x
    for i in range(ACCOUNTING_CASES):
        a,b=observation(100),observation(101)
        # Exact zero portfolio and zero-to-positive edge cases.
        if i%50==0:
            for row in a["rows"].values():row["raw"]="0"
        if i%73==0:
            for row in b["rows"].values():row["raw"]="0"
        state,r0=gate.advance(gate.initial(c),c,a,received_at=a["observed_at"])
        state,r=gate.advance(state,c,b,received_at=b["observed_at"])
        eq(r["gate"]["status"],"accepted_complete",i)
        eq(r["valuation_complete"],True,i)
        by_asset={}
        total=F(0)
        reserve=F(0)
        expected_alerts=set()
        actual_alerts={x["kind"] for x in r["alerts"]}
        for spec,detail in zip(c["accounts"],r["details"]):
            address=spec["address"]
            asset=spec["asset"]
            x,y=a["rows"][address],b["rows"][address]
            q0,q1=F(int(x["raw"]),10**spec["decimals"]),F(int(y["raw"]),10**spec["decimals"])
            p0,p1=F(a["prices"][asset]["usd"]),F(b["prices"][asset]["usd"])
            v=q1*p1
            by_asset[asset]=by_asset.get(asset,F(0))+v
            total+=v
            num(detail["quantity"],q1,(i,asset,"quantity"))
            num(detail["usd"],v,(i,asset,"value"))
            num(detail["net_usd"],v-q0*p0,(i,asset,"net"))
            num(detail["balance_effect_usd"],(q1-q0)*p0,(i,asset,"balance"))
            num(detail["price_effect_usd"],q1*(p1-p0),(i,asset,"price"))
            if spec["runway_eligible"]:
                if y["state"]=="initialized" and not y["delegated"]:reserve+=v
                else:expected_alerts.add("runway_account_restricted")
            if any(x.get(k)!=y.get(k) for k in ("program","authority","state","delegated")):
                expected_alerts.add("account_metadata_changed")
        num(r["total_usd"],total,(i,"total"))
        num(r["runway"]["eligible_usdc_value_usd"],reserve,(i,"reserve"))
        num(r["runway"]["indicative_months"],reserve/F(2000),(i,"runway"))
        for row in r["allocation"]:
            val=by_asset[row["asset"]]
            num(row["usd"],val,(i,"asset value"))
            if total:
                ratio=100*val/total
                num(row["percent"],ratio,(i,"allocation"),F(1,10**60))
                if ratio>65:expected_alerts.add("concentration_limit")
            else:eq(row["percent"],None,(i,"zero allocation"))
        if reserve/F(2000)<6:expected_alerts.add("runway_below_policy")
        if abs(F(b["prices"][p.USDC]["usd"])-1)>F(2,100):expected_alerts.add("usdc_price_deviation")
        policy_kinds={"concentration_limit","runway_below_policy","runway_account_restricted",
                      "usdc_price_deviation","account_metadata_changed"}
        eq(actual_alerts&policy_kinds,expected_alerts,(i,"policy flags"))
        # The independent exact oracle also verifies accumulated drift events
        # on the second observation against the initial accepted anchors.
        def drift(x,y):
            return y!=0 if x==0 else abs(y-x)*100>=5*x
        old_total=sum(F(int(a["rows"][s["address"]]["raw"]),10**s["decimals"])*F(a["prices"][s["asset"]]["usd"]) for s in c["accounts"])
        eq("portfolio_drift" in actual_alerts,drift(old_total,total),(i,"portfolio drift"))
        expected_positions=set()
        for spec in c["accounts"]:
            address=spec["address"]; asset=spec["asset"]
            for name,v0,v1 in (("balance",F(a["rows"][address]["raw"]),F(b["rows"][address]["raw"])),
                               ("price",F(a["prices"][asset]["usd"]),F(b["prices"][asset]["usd"]))):
                if drift(v0,v1):expected_positions.add((spec["label"],name))
        actual_positions={(x["account"],x["metric"]) for x in r["alerts"] if x["kind"]=="position_drift"}
        eq(actual_positions,expected_positions,(i,"position drift"))
        for k in actual_alerts:kinds[k]+=1
    return {"case_count":ACCOUNTING_CASES,"seed":SEED,"checks_passed":checks,
            "max_absolute_numeric_difference":format(float(max_error),".6e"),
            "numeric_reference":"Exact Fraction arithmetic; allocation ratios tolerate 1e-60 percentage points.",
            "policy_event_case_counts":dict(sorted(kinds.items())),
            "scope":"Two complete synthetic observations per case; independent valuation, decomposition, runway, concentration and drift oracle."}

def run():
    root=Path(__file__).resolve().parent
    health=health_audit()
    accounting=accounting_audit()
    files=("evidence_gate.py","portfolio.py","stress_evidence_gate.py","test_evidence_gate.py")
    return {"mode":"synthetic","version":"temporal-evidence-review-1.0",
            "source_sha256":{n:hashlib.sha256((root/n).read_bytes()).hexdigest() for n in files},
            "source_health":health,"accounting":accounting,
            "checks_passed":health["checks_passed"]+accounting["checks_passed"],
            "limitations":["No network, provider request, real portfolio, LLM evaluation, trading or transaction.",
                           "Health oracle uses stable balances and prices; accounting oracle uses complete observation pairs.",
                           "Temporal gate is an additive normalized-observation wrapper; original live CLI remains unchanged.",
                           "Clock and normalized observations must come from trusted caller; not proof of provider provenance or consensus health."]}
if __name__=="__main__":
    print(json.dumps(run(),indent=2))
