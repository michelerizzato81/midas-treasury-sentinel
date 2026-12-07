#!/usr/bin/env python3
"""Bounded, auditable Treasury Sentinel review. Default: offline synthetic replay.

Live mode uses an explicitly authorized local Unix-socket gateway, finalized
read-only Solana RPC, and the original portfolio engine. No credentials in this
client; no signing, transactions, trades or investment recommendations.
"""
from __future__ import annotations
import argparse, copy, datetime as dt, json, os, pathlib, sys, time, urllib.request
from decimal import Decimal as D, localcontext
import portfolio
import ask

ROOT=pathlib.Path(__file__).resolve().parent

def summarize(c,state,report,previous,*,number,elapsed,requested_delay):
    complete=report.get("valuation_complete") is True
    row={"cycle":number,"mode":report.get("mode"),"decision":report["decision"],
         "elapsed_seconds":round(elapsed,3),"previous_wait_seconds":requested_delay,
         "next_seconds":report["next_seconds"],"valuation_complete":complete,
         "new_event_kinds":[x["kind"] for x in report.get("new_events",[])],
         "state_preserved_on_failure":None,"finalized_slot":None,
         "observed_accounts":0,"valid_prices":0,"grounded_tools_verified":False}
    assert ask.execute(report,"summary")["result"]["decision"]==report["decision"]
    assert ask.execute(report,"events")["result"]["next_seconds"]==report["next_seconds"]
    assert ask.execute(report,"evidence")["result"]["evidence"]==report.get("evidence")
    assert ask.execute(report,"allocation")["result"]["total_usd"]==report.get("total_usd")
    row["grounded_tools_verified"]=True
    if complete:
        x=state["last_good"]
        assert x is not None and x["mode"]==report["mode"]
        e=report["evidence"];assert e["slot"]==x["slot"]
        row["observed_accounts"]=sum(v["status"]=="observed" for v in x["rows"].values())
        row["valid_prices"]=sum(v is not None for v in x["prices"].values())
        assert row["observed_accounts"]==len(c["accounts"])
        assert row["valid_prices"]==len({v["asset"] for v in c["accounts"]})
        if report["mode"]=="live":row["finalized_slot"]=e["slot"]
        with localcontext() as ctx:
            ctx.prec=70
            assert sum(D(v["usd"]) for v in report["details"])==D(report["total_usd"])
            for v in report["details"]:
                if "net_usd" in v:
                    assert D(v["net_usd"])==D(v["balance_effect_usd"])+D(v["price_effect_usd"])
    else:
        assert report.get("total_usd") is None
        assert report["decision"]=="BACKOFF"
        assert state["last_good"]==previous["last_good"]
        assert state["anchor"]==previous["anchor"]
        assert state["position_anchors"]==previous["position_anchors"]
        row["state_preserved_on_failure"]=True
    return row

def run_cycles(c,source,cycles,*,mode,wait=time.sleep,monotonic=time.monotonic,max_seconds=300,emit=None):
    if mode not in ("synthetic","live") or type(cycles) is not int or not 1<=cycles<=8:
        raise ValueError("Invalid bounded review")
    if mode=="live" and cycles>3:raise ValueError("Live review limited to three observations")
    state=portfolio.initial(c); rows=[]; reports=[]
    start=monotonic(); delay=None
    for i in range(cycles):
        before=copy.deepcopy(state)
        if monotonic()-start>=max_seconds:raise TimeoutError("Review time budget exceeded")
        try:
            obs=source(state["last_good"]["slot"] if state["last_good"] else None)
            if obs.get("mode")!=mode:raise ValueError("Unexpected observation mode")
            state,report=portfolio.step(state,c,obs)
        except Exception as e:
            state,report=portfolio.failure(before,c,type(e).__name__)
        row=summarize(c,state,report,before,number=i+1,elapsed=monotonic()-start,requested_delay=delay)
        rows.append(row);reports.append(report)
        if emit:emit(row)
        if i+1<cycles:
            delay=report["next_seconds"]
            if monotonic()-start+delay>=max_seconds:raise TimeoutError("Next observation exceeds review budget")
            wait(delay)
    return {"mode":mode,"observations":rows,"cycles_completed":len(rows),
            "complete_valuations":sum(x["valuation_complete"] for x in rows),
            "all_grounded_tools_verified":all(x["grounded_tools_verified"] for x in rows),
            "all_failure_states_preserved":all(x["state_preserved_on_failure"] is not False for x in rows),
            "data_attribution":"Data by CoinGecko API" if mode=="live" else "Synthetic fixtures only",
            "transaction_or_trade":False}

def demo():
    c=portfolio.demo_config()
    # Synthetic time is advanced, not slept in real time. These scenarios are NOT live.
    x=portfolio.fixture(c,101,sol="90",usdc="9000",solprice="90",msolprice="112")
    same=portfolio.fixture(c,102,sol="90",usdc="9000",solprice="90",msolprice="112")
    missing=portfolio.fixture(c,103,sol="90",usdc="9000",solprice="90",msolprice="112")
    missing["prices"][portfolio.USDC]=None
    recovered=portfolio.fixture(c,105,sol="90",usdc="9000",solprice="90",msolprice="112")
    next_good=portfolio.fixture(c,106,sol="90",usdc="9000",solprice="90",msolprice="112")
    seq=iter([portfolio.fixture(c),x,same,missing,None,recovered,next_good])
    def source(minimum_slot):
        v=next(seq)
        if v is None:raise OSError("Synthetic source failure")
        return v
    t=[0]
    def wait(n):t[0]+=n
    out=run_cycles(c,source,7,mode="synthetic",wait=wait,monotonic=lambda:t[0],max_seconds=10000)
    out["simulated_waits"]=True
    return out

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a,**kw):raise ValueError("Unexpected redirect")

def make_rpc(c,fetch=None):
    addresses=[a["address"] for a in c["accounts"]]
    def call(url,payload=None,headers=None):
        if headers or url!="https://api.mainnet-beta.solana.com" or not isinstance(payload,dict) or set(payload)!={"jsonrpc","id","method","params"} or payload["jsonrpc"]!="2.0" or type(payload["id"]) is not int or payload["id"]!=1 or payload["method"]!="getMultipleAccounts":
            raise ValueError("RPC outside reviewed read-only scope")
        actual,options=payload["params"]
        if actual!=addresses or options.get("commitment")!="finalized" or options.get("encoding")!="jsonParsed" or set(options)-{"commitment","encoding","minContextSlot"}:
            raise ValueError("Unexpected RPC parameters")
        if "minContextSlot" in options:portfolio.core.integer(options["minContextSlot"])
        if fetch is None:
            req=urllib.request.Request(url,data=json.dumps(payload).encode(),headers={"Content-Type":"application/json","Accept":"application/json","User-Agent":"MIDAS-Treasury-Review/1"},method="POST")
            with urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect()).open(req,timeout=12) as res:
                if res.status!=200:raise ValueError("RPC unavailable")
                raw=res.read(1000001)
                if not raw or len(raw)>1000000:raise ValueError("Response size")
                reply=json.loads(raw,parse_float=D)
        else:reply=fetch(url,payload)
        if not isinstance(reply,dict) or reply.get("jsonrpc","2.0")!="2.0" or type(reply.get("id")) is not int or reply["id"]!=1 or "error" in reply:raise ValueError("Invalid RPC envelope")
        return reply
    return call

def gateway_source(c,client,clock=time.time,rpc=None):
    assets=sorted({a["asset"] for a in c["accounts"]})
    if not set(assets)<={"SOL",portfolio.USDC,portfolio.MSOL} or client.mode!="live":
        raise ValueError("Unsupported gateway scope")
    checked_rpc=make_rpc(c,rpc)
    def collect(minimum_slot):
        balances=portfolio.rpc_balances(c,minimum_slot,fetch=checked_rpc,clock=clock)
        quotes=client.treasury_prices(assets)
        if set(quotes)!=set(assets):raise ValueError("Gateway scope mismatch")
        now=int(clock())
        prices={a:portfolio.price_point({"usd":q["usd"],"last_updated_at":q["at"]},now) for a,q in quotes.items()}
        return {"mode":"live",**balances,"observed_at":now,"prices":prices}
    return collect

def main():
    os.umask(0o077)
    p=argparse.ArgumentParser(description=__doc__)
    mode=p.add_mutually_exclusive_group(required=True);mode.add_argument("--demo",action="store_true");mode.add_argument("--live",action="store_true")
    p.add_argument("--gateway-socket",type=pathlib.Path)
    p.add_argument("--cycles",type=int,default=3)
    p.add_argument("--output",type=pathlib.Path,help="New private aggregate report path")
    args=p.parse_args()
    if args.demo:
        if args.gateway_socket:p.error("Demo accepts no live gateway")
        result=demo()
    else:
        if not args.gateway_socket or not 1<=args.cycles<=3:p.error("Supply private gateway socket and 1–3 cycles")
        sys.path.insert(0,str(ROOT/"backend"))
        from client import Client
        raw=json.loads((ROOT/"portfolio.example.json").read_text())
        # Explicit short review policy, not the original long-running example policy.
        raw["policy"].update(normal_seconds=60,rapid_seconds=30,max_backoff_seconds=120)
        c=portfolio.cfg(raw)
        client=Client(args.gateway_socket,mode="live")
        status=client.request({"status":True})["status"]
        if status["mode"]!="live" or "treasury-sentinel" not in status["counts"]:raise ValueError("Approved gateway unavailable")
        result=run_cycles(c,gateway_source(c,client),args.cycles,mode="live",emit=lambda row:print(json.dumps(row),file=sys.stderr,flush=True))
        result["review_policy"]=c["policy"]
        result["provider_access"]="authenticated_private_gateway"
        result["subscription_tier_independently_verified"]=False
    if args.output:
        fd=os.open(args.output,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,"w") as f:json.dump(result,f,indent=2);f.write("\n")
    print(json.dumps(result,indent=2))
    return 0 if args.demo or result["complete_valuations"]==args.cycles else 2
if __name__=="__main__":
    try:raise SystemExit(main())
    except Exception as e:raise SystemExit("Stopped safely ("+type(e).__name__+")")
