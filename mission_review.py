#!/usr/bin/env python3
"""Goal-driven read-only mission layer for the bounded Treasury Sentinel review.

Runs deterministic, allowlisted report tools, not instructions from an LLM.
No external calls or changes to the underlying observation budget.
"""
import argparse
from copy import deepcopy
import hashlib
import json
import ask

PERSISTENT={
    "runway_account_restricted":(10,"reserve_access","runway"),
    "runway_below_policy":(20,"operating_runway","runway"),
    "usdc_price_deviation":(30,"price_reference","allocation"),
    "concentration_limit":(40,"diversification","allocation"),
}
EVENT_TOOLS={
    "portfolio_drift":("allocation","reconcile_value_change"),
    "position_drift":("account","inspect_position_change"),
    "account_metadata_changed":("account","inspect_account_metadata"),
    "account_availability_changed":("account","inspect_account_availability"),
    "source_recovered":("evidence","verify_recovered_source"),
}
MAX_TOOLS=6

def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":"),
                                     ensure_ascii=True,allow_nan=False).encode()).hexdigest()

def incident_key(alert):
    kind=alert["kind"]
    if kind=="runway_below_policy":return (kind,"configured_scope")
    return (kind,alert["account"] if kind=="runway_account_restricted" else alert["asset"])

def complete_evidence(report):
    return (report.get("valuation_complete") is True
            and report.get("decision") in ("BASELINE","WATCH","INVESTIGATE")
            and report.get("gate",{}).get("status")=="accepted_complete")

class Mission:
    """One bounded run, same scope as its gate. No persistence across runs.

    Report hashes are integrity identifiers, not signatures or source attestation.
    Output can contain the scoped private report values; do not publish live output.
    """
    def __init__(self):
        self.cycle=0
        self.open={}
        self.evidence_gap=False

    def review(self,report):
        self.cycle+=1
        n=self.cycle
        complete=complete_evidence(report)
        transitions=[]; current={}; candidates=[]
        def task(tool,account,reason,priority,pointer):
            # Report-only tools; never dispatch external requests.
            ask.selection({"tool":tool,"account":account})
            candidates.append({"tool":tool,"account":account,"reason":reason,
                               "priority":priority,"report_pointer":pointer})
        task("summary","","explain_underlying_decision",0,"/decision")
        task("evidence","","identify_current_evidence",1,"/evidence" if "evidence" in report else "/gate")
        if complete:
            if self.evidence_gap:transitions.append({"event":"EVIDENCE_RECOVERED"})
            self.evidence_gap=False
            for i,a in enumerate(report.get("alerts",[])):
                if a.get("kind") not in PERSISTENT:continue
                k=incident_key(a)
                if k in current:raise ValueError("Duplicate persistent policy incident")
                current[k]=(i,a)
            for k,old in sorted(self.open.items()):
                if k not in current:
                    transitions.append({"event":"RESOLVED","kind":k[0],"scope":k[1],
                                        "opened_cycle":old["opened_cycle"]})
                    priority,goal,tool=PERSISTENT[k[0]]
                    task(tool,"","verify_resolution_"+goal,priority+5,"/alerts")
                    if k[0]=="runway_account_restricted":
                        task("account",k[1],"verify_reserve_access_resolution",16,"/details")
            next_open={}
            for k,(i,a) in sorted(current.items()):
                old=self.open.get(k)
                priority,goal,tool=PERSISTENT[k[0]]
                event="OPENED" if old is None else ("RESUMED" if old["status"]=="unknown" else "CONTINUED")
                item={"kind":k[0],"scope":k[1],"goal":goal,"status":"active",
                      "opened_cycle":old["opened_cycle"] if old else n,
                      "last_confirmed_cycle":n,"current_alert_pointer":"/alerts/"+str(i)}
                transitions.append({"event":event,"kind":k[0],"scope":k[1],"opened_cycle":item["opened_cycle"]})
                next_open[k]=item
                task(tool,"",goal,priority,item["current_alert_pointer"])
                if k[0]=="runway_account_restricted":
                    task("account",k[1],"inspect_restricted_reserve",priority+1,item["current_alert_pointer"])
            self.open=next_open
            for i,a in enumerate(report.get("new_events",[])):
                kind=a.get("kind")
                if kind not in EVENT_TOOLS:continue
                tool,reason=EVENT_TOOLS[kind]
                task(tool,a.get("account","") if tool=="account" else "",reason,50,"/new_events/"+str(i))
            if report.get("new_events"):task("events","","review_new_events",45,"/new_events")
        else:
            if not self.evidence_gap:transitions.append({"event":"EVIDENCE_GAP_OPENED"})
            self.evidence_gap=True
            for k,old in sorted(self.open.items()):
                if old["status"]!="unknown":
                    transitions.append({"event":"SUSPENDED","kind":k[0],"scope":k[1],"opened_cycle":old["opened_cycle"]})
                self.open[k]={**old,"status":"unknown","current_alert_pointer":None}
            task("alerts","","identify_incomplete_or_rejected_evidence",2,"/alerts")
        # Merge identical tool calls while retaining their separate grounded reasons.
        merged={}
        for item in sorted(candidates,key=lambda x:(x["priority"],x["tool"],x["account"],x["reason"],x["report_pointer"])):
            key=(item["tool"],item["account"])
            if key not in merged:merged[key]={"tool":key[0],"account":key[1],"priority":item["priority"],"reasons":[]}
            merged[key]["reasons"].append({"reason":item["reason"],"report_pointer":item["report_pointer"]})
        ordered=list(merged.values())
        executed=[]
        for item in ordered[:MAX_TOOLS]:
            result=ask.execute(report,item["tool"],item["account"])
            executed.append({**item,"result":result,"result_sha256":digest(result)})
        runway=report.get("runway") if complete else None
        runway_status=("unknown" if not complete else
                       "not_configured" if not runway or not runway.get("eligible_accounts") or runway.get("configured_monthly_expense_usd") is None
                       else "below_policy" if any(k[0]=="runway_below_policy" for k in current) else
                       "observed_within_policy" if runway.get("indicative_months") is not None else "unknown")
        disposition=("NEEDS_EVIDENCE" if not complete else
                     "OPERATOR_REVIEW" if self.open or report.get("new_events") or transitions else "MONITOR")
        return {"schema":"midas.treasury.mission.v1","cycle":n,
                "mode":report.get("mode"),"evidence_complete":complete,
                "underlying_decision":report["decision"],"disposition":disposition,
                "runway_goal":runway_status,"source_gap_open":self.evidence_gap,
                "next_seconds":report["next_seconds"],
                "incident_transitions":transitions,"open_incidents":deepcopy(list(self.open.values())),
                "executed_report_tools":executed,"deferred_report_tools":ordered[MAX_TOOLS:],
                "report_sha256":digest(report),"grounded_report":deepcopy(report),
                "scope":"Local read-only report tools. No additional collection, trade, transfer, or external action."}

def demo():
    import portfolio as p
    import guarded_trace as g
    c=p.demo_config()
    base=p.fixture(c,100)
    low=lambda slot:p.fixture(c,slot,sol="90",usdc="9000",solprice="90",msolprice="112")
    partial=low(103);partial["prices"][p.USDC]=None
    regressed=low(102)
    regressed["observed_at"]=regressed["balance_at"]=partial["observed_at"]+1
    for q in regressed["prices"].values():q["at"]=regressed["observed_at"]-10
    restricted=low(105)
    addr=next(a["address"] for a in c["accounts"] if a["asset"]==p.USDC)
    restricted["rows"][addr]["state"]="frozen"
    seq=iter([base,low(101),low(102),partial,regressed,low(104),restricted,p.fixture(c,106)])
    wall=[base["observed_at"]]; elapsed=[0]
    def source(minimum):
        x=next(seq);wall[0]=x["observed_at"];return x,False
    def wait(n):elapsed[0]+=n
    result=g.run_cycles(c,source,8,mode="synthetic",clock=lambda:wall[0],
                        wait=wait,monotonic=lambda:elapsed[0],max_seconds=10000,
                        review=Mission().review)
    result["simulated_waits"]=True
    result["mission_demo"]=True
    return result

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo",action="store_true",required=True)
    parser.parse_args()
    print(json.dumps(demo(),indent=2,sort_keys=True,allow_nan=False))
