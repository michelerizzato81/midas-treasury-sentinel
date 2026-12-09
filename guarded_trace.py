#!/usr/bin/env python3
"""Opt-in bounded Treasury review through the temporal gate.

No live default. Reuses the existing private gateway and exact finalized RPC
scope. No credentials, writes to chain, new permissions or polling service.
"""
import argparse
import copy
from contextlib import nullcontext
import datetime as dt
import json
import os
from pathlib import Path
import sys
import time
import agent_trace as original
import evidence_gate as gate
import portfolio as p
from backend.gateway import CUTOFF

ROOT=Path(__file__).resolve().parent

class StopReview(Exception):
    """Stop rather than attempting an unapproved or expired request."""

def live_time(clock):
    now=int(clock())
    if not 0<=now<CUTOFF:
        raise StopReview("local_cutoff_or_clock")
    return now

def guarded_source(config,client,clock=time.time,rpc=None):
    if client.mode!="live":
        raise ValueError("Explicit live gateway required")
    assets=sorted({a["asset"] for a in config["accounts"]})
    if not assets or not set(assets)<={"SOL",p.USDC,p.MSOL}:
        raise ValueError("Unsupported gateway scope")
    checked_rpc=original.make_rpc(config,rpc)
    def collect(minimum_slot):
        live_time(clock)
        balances=p.rpc_balances(config,minimum_slot,fetch=checked_rpc,clock=clock)
        live_time(clock)
        # Preserve a well-formed on-chain observation if the quote request fails.
        # Stop the review after this partial observation; never retry a denied
        # or unavailable provider automatically.
        stop=False
        try:
            quotes=client.treasury_prices(assets)
            if set(quotes)!=set(assets):raise ValueError("Gateway scope mismatch")
            now=live_time(clock)
            prices={a:p.price_point({"usd":q["usd"],"last_updated_at":q["at"]},now)
                    for a,q in quotes.items()}
        except StopReview:
            raise
        except Exception:
            now=live_time(clock)
            prices={a:None for a in assets}
            stop=True
        return {"mode":"live",**balances,"observed_at":now,"prices":prices},stop
    return collect

def run_cycles(config,source,cycles,*,mode,clock=time.time,
               wait=time.sleep,monotonic=time.monotonic,max_seconds=300,emit=None,review=None,memory=None,counterfactual=False):
    if mode not in ("synthetic","live") or type(cycles) is not int or not 1<=cycles<=(3 if mode=="live" else 8):
        raise ValueError("Invalid bounded review")
    if type(max_seconds) is not int or not 1<=max_seconds<=(300 if mode=="live" else 10000):
        raise ValueError("Invalid time budget")
    if memory is not None and review is not None:
        raise ValueError("Persistent mission owns its review state")
    state=gate.initial(config,mode) if memory is None else memory.begin(config,mode)
    rows=[]; start=monotonic(); delay=None; reason=None
    for i in range(cycles):
        if monotonic()-start>=max_seconds:
            reason="time_budget";break
        if mode=="live":
            try:live_time(clock)
            except StopReview:reason="local_cutoff_or_clock";break
        if memory is not None and not memory.ready(int(clock())):
            reason="persistent_backoff_or_capacity";break
        previous=copy.deepcopy(state["agent"])
        minimum=state["watermark"]["slot"] if state["watermark"] else None
        stop=False
        persisted=None
        if memory is None:
            try:
                obs,stop=source(minimum)
                received=int(clock())
                if mode=="live":live_time(lambda:received)
                if monotonic()-start>=max_seconds:
                    reason="time_budget";break
                state,report=gate.advance(state,config,obs,received_at=received)
            except StopReview:
                reason="local_cutoff_or_clock";break
            except Exception:
                state,report=gate.unavailable(state,config)
        else:
            started_at=int(clock())
            try:
                obs,stop=source(minimum)
            except StopReview:
                reason="local_cutoff_or_clock";break
            except Exception:
                obs=None
            received=int(clock())
            if mode=="live":
                try:live_time(lambda:received)
                except StopReview:reason="local_cutoff_or_clock";break
            if received<started_at:
                reason="receipt_clock_regressed";break
            if monotonic()-start>=max_seconds:
                reason="time_budget";break
            # Journal errors propagate; never turn a failed commit into a
            # transport retry. Commit the entire gate/mission transition first.
            state,report,persisted=memory.record(obs,received,provider_stop=stop)
        row=original.summarize(config,state["agent"],report,previous,number=i+1,
                                elapsed=monotonic()-start,requested_delay=delay)
        row.update(minimum_requested_slot=minimum if mode=="live" else None,
                   gate_status=report["gate"]["status"],
                   gate_category=report["gate"].get("category"),
                   last_seen_slot=state["watermark"]["slot"] if state["watermark"] and mode=="live" else None)
        if memory is not None:
            row["mission"]=persisted
        elif review is not None:
            row["mission"]=review(copy.deepcopy(report))
        if counterfactual:
            from counterfactual import analyze
            row["counterfactual"]=analyze(config,state["agent"]["last_good"],report)
        rows.append(row)
        if emit:emit(row)
        if stop:
            reason="gateway_failure_no_retry";break
        if i+1<cycles:
            delay=report["next_seconds"]
            if monotonic()-start+delay>=max_seconds:
                reason="time_budget";break
            if mode=="live" and int(clock())+delay>=CUTOFF:
                reason="local_cutoff_or_clock";break
            wait(delay)
    result={"mode":mode,"temporal_gate":True,"observations":rows,
            "cycles_requested":cycles,"cycles_completed":len(rows),
            "complete_valuations":sum(x["valuation_complete"] for x in rows),
            "all_grounded_tools_verified":bool(rows) and all(x["grounded_tools_verified"] for x in rows),
            "all_failure_states_preserved":all(x["state_preserved_on_failure"] is not False for x in rows),
            "stop_reason":reason,
            "data_attribution":"Data by CoinGecko API" if mode=="live" else "Synthetic fixtures only",
            "transaction_or_trade":False}
    if memory is not None:result["persistent_memory"]=memory.summary()
    return result

def demo():
    c=p.demo_config()
    base=p.fixture(c,100)
    partial=p.fixture(c,103);partial["prices"][p.USDC]=None
    regression=p.fixture(c,102)
    regression["observed_at"]=regression["balance_at"]=partial["observed_at"]+1
    for q in regression["prices"].values():q["at"]=regression["observed_at"]-10
    seq=iter([base,partial,regression,p.fixture(c,104)])
    wall=[base["observed_at"]]; elapsed=[0]
    def source(minimum):
        x=next(seq);wall[0]=x["observed_at"];return x,False
    def wait(n):elapsed[0]+=n
    result=run_cycles(c,source,4,mode="synthetic",clock=lambda:wall[0],
                      wait=wait,monotonic=lambda:elapsed[0],max_seconds=10000)
    result["simulated_waits"]=True
    return result

def private_mission_path(path):
    """Live mission details stay in a new file in an operator-owned private directory."""
    if path is None or path.exists() or path.is_symlink():
        raise ValueError("New private mission output required")
    parent=path.parent.stat()
    if not path.parent.is_dir() or parent.st_uid!=os.getuid() or parent.st_mode&0o077:
        raise ValueError("Use an existing operator-owned 0700 output directory")

def main():
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    m=parser.add_mutually_exclusive_group(required=True)
    m.add_argument("--demo",action="store_true")
    m.add_argument("--live",action="store_true")
    parser.add_argument("--gateway-socket",type=Path)
    parser.add_argument("--cycles",type=int,default=3)
    parser.add_argument("--output",type=Path)
    parser.add_argument("--mission",action="store_true",help="Opt-in local goal/incident review; live output must be private")
    parser.add_argument("--memory",type=Path,help="Existing private mission journal; requires live mission mode")
    parser.add_argument("--expected-head",help="Optional independently retained exact journal head")
    parser.add_argument("--counterfactual",action="store_true",help="Opt-in local policy sensitivities; live requires private mission mode")
    args=parser.parse_args()
    if args.counterfactual and args.live and not args.mission:
        parser.error("Live counterfactual requires private mission mode")
    if args.memory and not (args.live and args.mission):
        parser.error("Persistent journal requires explicit live mission mode")
    if args.expected_head and not args.memory:
        parser.error("Expected head requires a journal")
    if args.demo:
        if args.gateway_socket:parser.error("Demo accepts no live gateway")
        if args.counterfactual:
            from counterfactual import demo as counterfactual_demo
            result=counterfactual_demo()
        elif args.mission:
            from mission_review import demo as mission_demo
            result=mission_demo()
        else:result=demo()
    else:
        if not args.gateway_socket or not 1<=args.cycles<=3:
            parser.error("Supply approved private gateway socket and 1–3 cycles")
        if args.mission:private_mission_path(args.output)
        live_time(time.time)
        sys.path.insert(0,str(ROOT/"backend"))
        from client import Client
        raw=json.loads((ROOT/"portfolio.example.json").read_text())
        raw["policy"].update(normal_seconds=60,rapid_seconds=30,max_backoff_seconds=120)
        c=p.cfg(raw)
        review=None
        context=nullcontext(None)
        if args.memory:
            from mission_memory import Journal
            context=Journal(args.memory,c,"live",expected_head=args.expected_head)
        elif args.mission:
            from mission_review import Mission
            review=Mission().review
        with context as memory:
            client=Client(args.gateway_socket,mode="live")
            status=client.request({"status":True})["status"]
            if status["mode"]!="live" or "treasury-sentinel" not in status["counts"]:
                raise ValueError("Approved gateway unavailable")
            if status.get("paused_until",0)>int(time.time()):raise StopReview("gateway_paused")
            result=run_cycles(c,guarded_source(c,client),args.cycles,mode="live",
                              review=review,memory=memory,counterfactual=args.counterfactual,
                              emit=None if args.mission else lambda row:print(json.dumps(row),file=sys.stderr,flush=True))
        result.update(review_policy=c["policy"],provider_access="authenticated_private_gateway",
                      subscription_tier_independently_verified=False)
    if args.output:
        fd=os.open(args.output,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,"w") as f:json.dump(result,f,indent=2);f.write("\n")
    if args.live and args.mission:
        aggregate={"mode":result["mode"],"cycles_completed":result["cycles_completed"],
                   "complete_valuations":result["complete_valuations"],"stop_reason":result["stop_reason"],
                   "private_mission_report_written":True}
        if args.memory:aggregate["persistent_memory"]=result["persistent_memory"]
        print(json.dumps(aggregate,indent=2))
    else:print(json.dumps(result,indent=2))
    return 0 if args.demo or result["complete_valuations"]==args.cycles else 2

if __name__=="__main__":
    try:raise SystemExit(main())
    except Exception as e:raise SystemExit("Stopped safely ("+type(e).__name__+")")
