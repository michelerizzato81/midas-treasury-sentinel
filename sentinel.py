#!/usr/bin/env python3
"""Treasury Sentinel: bounded autonomous, read-only Solana observation agent."""
from __future__ import annotations
import argparse, datetime as dt, json, os, pathlib, tempfile, time
from decimal import Decimal
from urllib.request import Request, urlopen
from urllib.parse import urlencode

D=Decimal
CG="https://pro-api.coingecko.com/api/v3/simple/price"
RPC="https://api.mainnet-beta.solana.com"
CG_SOURCE="https://www.coingecko.com/en/api"
RPC_SOURCE="https://solana.com/docs/rpc/http/getmultipleaccounts"
BASE58="123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
MAX_ACCOUNTS=20
MAX_PRICE_AGE=300
ATTRIBUTION="Data provided by CoinGecko"
VERSION="0.2"
def public_address(s):
    if not isinstance(s,str) or not s or len(s)>44 or any(c not in BASE58 for c in s): raise ValueError("Invalid address")
    n=0
    for c in s: n=n*58+BASE58.index(c)
    if (n.bit_length()+7)//8+len(s)-len(s.lstrip("1"))!=32: raise ValueError("Invalid address")
    return s
def integer(x):
    if type(x) is not int or x<0: raise ValueError("Invalid nonnegative integer")
    return x
def dec(x):
    n=D(str(x))
    if not n.is_finite(): raise ValueError("Nonfinite number")
    return n
def policy(p):
    normal=integer(p.get("normal_seconds",120)); rapid=integer(p.get("rapid_seconds",60)); limit=integer(p.get("max_backoff_seconds",900))
    t=dec(p.get("threshold_percent","5"))
    if not 30<=rapid<=normal<=limit<=3600 or not 0<t<=100: raise ValueError("Invalid policy")
    return {"threshold_percent":str(t),"normal_seconds":normal,"rapid_seconds":rapid,"max_backoff_seconds":limit}
def config(c):
    p=policy(c.get("policy",{})); rows=c["accounts"]
    if not isinstance(rows,list) or not 1<=len(rows)<=MAX_ACCOUNTS: raise ValueError("Invalid watchlist size")
    seen=set()
    for row in rows:
        a=public_address(row["address"])
        if a in seen: raise ValueError("Duplicate account")
        seen.add(a)
        if not isinstance(row.get("label"),str) or not row["label"] or len(row["label"])>120: raise ValueError("Invalid label")
    return {"accounts":rows,"policy":p}
def request_json(url,payload=None,headers=None):
    h={"Accept":"application/json","User-Agent":"MIDAS-Treasury-Sentinel/0.2"}
    h.update(headers or {})
    body=None
    if payload is not None: body=json.dumps(payload).encode(); h["Content-Type"]="application/json"
    with urlopen(Request(url,data=body,headers=h),timeout=15) as r:
        raw=r.read(1_000_001)
        if len(raw)>1_000_000: raise ValueError("Response too large")
        return json.loads(raw,parse_float=D)
def collect(c,key,minimum_slot=None,fetch=request_json,clock=time.time):
    c=config(c)
    if not key: raise ValueError("Authorized CoinGecko key unavailable")
    if dt.datetime.now(dt.timezone.utc).date()>dt.date(2026,12,31) and os.environ.get("MIDAS_HACKATHON_KEY")=="1":
        raise ValueError("Hackathon access expired")
    price=fetch(CG+"?"+urlencode({"ids":"solana","vs_currencies":"usd","include_last_updated_at":"true"}),headers={"x-cg-pro-api-key":key})["solana"]
    opts={"commitment":"finalized","encoding":"base64","dataSlice":{"offset":0,"length":0}}
    if minimum_slot is not None: opts["minContextSlot"]=integer(minimum_slot)
    response=fetch(RPC,{"jsonrpc":"2.0","id":1,"method":"getMultipleAccounts","params":[[a["address"] for a in c["accounts"]],opts]})
    if response.get("id")!=1 or "error" in response: raise ValueError("RPC rejected request")
    result=response["result"]; values=result["value"]; slot=integer(result["context"]["slot"])
    if minimum_slot is not None and slot<minimum_slot: raise ValueError("RPC slot regressed")
    if len(values)!=len(c["accounts"]): raise ValueError("RPC result length mismatch")
    rows={}
    for item,val in zip(c["accounts"],values):
        a=item["address"]
        if val is not None and type(val.get("executable")) is not bool: raise ValueError("Invalid RPC executable flag")
        rows[a]=None if val is None else {"lamports":integer(val["lamports"]),"owner":public_address(val["owner"]),"executable":val["executable"]}
    return {"mode":"live","observed_at":int(clock()),"price_at":integer(price["last_updated_at"]),"usd_per_sol":str(dec(price["usd"])),"slot":slot,"rows":rows}
def validate(x,c,previous=None):
    if x["mode"] not in ("live","synthetic"): raise ValueError("Invalid source mode")
    integer(x["slot"]); integer(x["observed_at"]); integer(x["price_at"])
    price=dec(x["usd_per_sol"])
    if price<=0 or not -30<=x["observed_at"]-x["price_at"]<=MAX_PRICE_AGE: raise ValueError("Invalid or stale price")
    if set(x["rows"])!={a["address"] for a in c["accounts"]}: raise ValueError("Watchlist mismatch")
    if previous:
        if previous["mode"]!=x["mode"]: raise ValueError("Synthetic/live mismatch")
        if any(x[k]<previous[k] for k in ("slot","observed_at","price_at")): raise ValueError("Observation order regressed")
        if x["price_at"]==previous["price_at"] and price!=dec(previous["usd_per_sol"]): raise ValueError("Price changed at same source timestamp")
        if x["slot"]==previous["slot"] and x["rows"]!=previous["rows"]: raise ValueError("Account state changed at same finalized slot")
    for value in x["rows"].values():
        if value is not None:
            integer(value["lamports"])
            public_address(value["owner"])
            if type(value["executable"]) is not bool: raise ValueError("Invalid executable flag")
    return price
def initial(): return {"version":VERSION,"last_good":None,"anchors":{},"failures":0,"events":0}
def failure(state,p,category):
    n=state["failures"]+1
    report={"version":VERSION,"mode":"unavailable","decision":"BACKOFF","reason":"Source unavailable or inconsistent; prior evidence retained.","category":category,"consecutive_failures":n,"next_seconds":min(p["max_backoff_seconds"],p["normal_seconds"]*2**min(n,10)),"alerts":[]}
    return {**state,"failures":n},report
def observe(state,current,c):
    c=config(c); p=c["policy"]; prev=state["last_good"]; price=validate(current,c,prev)
    anchors=dict(state["anchors"]); alerts=[]; details=[]
    threshold=dec(p["threshold_percent"])
    for item in c["accounts"]:
        a=item["address"]; v=current["rows"][a]; old=prev["rows"].get(a) if prev else None
        label=item["label"]
        if v is None:
            if old is not None or not prev: alerts.append({"account":label,"kind":"account_missing","reason":"RPC returned null; not equivalent to zero balance"})
            anchors.pop(a,None)
            details.append({"account":label,"address":a,"status":"missing"}); continue
        b=D(v["lamports"])/D(10**9)
        row={"account":label,"address":a,"status":"observed","sol":str(b),"usd":str(b*price)}
        if old is not None:
            prior_b=D(old["lamports"])/D(10**9); q=dec(prev["usd_per_sol"])
            flow=(b-prior_b)*q; market=b*(price-q)
            row.update(net_usd=str(b*price-prior_b*q),balance_effect_usd=str(flow),price_effect_usd=str(market))
            if v["owner"]!=old["owner"] or v["executable"]!=old["executable"]:
                alerts.append({"account":label,"kind":"metadata_changed","reason":"Finalized account owner or executable flag changed"})
        elif prev:
            alerts.append({"account":label,"kind":"account_reappeared","reason":"Previously missing account now observed"})
        anchor=anchors.get(a)
        if anchor is None: anchors[a]={"sol":str(b),"price":str(price),"slot":current["slot"]}
        else:
            ab=dec(anchor["sol"]); ap=dec(anchor["price"]); kinds=[]
            for metric,base,value in (("balance",ab,b),("price",ap,price),("valuation",ab*ap,b*price)):
                if base==0:
                    if value!=0: kinds.append({"metric":metric,"change":"zero_to_nonzero"})
                else:
                    change=(value-base)/base*100
                    if abs(change)>=threshold: kinds.append({"metric":metric,"percent":str(change),"threshold_percent":str(threshold)})
            if kinds:
                alerts.append({"account":label,"kind":"threshold_crossed","anchor_slot":anchor["slot"],"metrics":kinds,"reason":"Change relative to the retained event anchor crossed policy threshold"})
                anchors[a]={"sol":str(b),"price":str(price),"slot":current["slot"]}
        details.append(row)
    if state["failures"]: alerts.append({"kind":"source_recovered","reason":"Fresh consistent evidence obtained after source failure"})
    report={"version":VERSION,"mode":current["mode"],"decision":"INVESTIGATE" if alerts else ("BASELINE" if prev is None else "WATCH"),"reason":"New evidence warrants inspection" if alerts else "No new alert threshold crossed","next_seconds":p["rapid_seconds"] if alerts else p["normal_seconds"],"alerts":alerts,"details":details,"evidence":{"slot":current["slot"],"observed_at":current["observed_at"],"price_at":current["price_at"],"price_age_seconds":current["observed_at"]-current["price_at"],"usd_per_sol":str(price),"commitment":"finalized" if current["mode"]=="live" else "synthetic"},"policy":p,"sources":[{"name":ATTRIBUTION,"url":CG_SOURCE},{"name":"Solana finalized RPC","url":RPC_SOURCE}],"limitations":["Native SOL lamports only; not total treasury NAV","Net balance effects do not identify underlying transfers","No signing, transactions or investment recommendations","Account labels are watchlist descriptions, not an ownership proof"]}
    new={"version":VERSION,"last_good":current,"anchors":anchors,"failures":0,"events":state["events"]+len(alerts)}
    return new,report
def atomic(path,data):
    path=pathlib.Path(path); path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=path.parent,prefix=".sentinel-")
    try:
        with os.fdopen(fd,"w") as f: json.dump(data,f,indent=2); f.write("\n")
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
def run_cycle(state,c,collector):
    try:
        x=collector(c,state["last_good"]["slot"] if state["last_good"] else None)
        return observe(state,x,c)
    except Exception as e:
        return failure(state,c["policy"],type(e).__name__)
def demo():
    c=config({"accounts":[{"label":"Synthetic reserve","address":"11111111111111111111111111111111"}]})
    a=c["accounts"][0]["address"]
    first={"mode":"synthetic","slot":100,"observed_at":1000,"price_at":990,"usd_per_sol":"100","rows":{a:{"lamports":100_000_000_000,"owner":a,"executable":False}}}
    second={**first,"slot":101,"observed_at":1060,"price_at":1050,"usd_per_sol":"90","rows":{a:{**first["rows"][a],"lamports":90_000_000_000}}}
    third={**second,"slot":102,"observed_at":1120,"price_at":1110}
    s,r1=observe(initial(),first,c); s,r2=observe(s,second,c); s,r3=failure(s,c["policy"],"SyntheticNetworkError"); s,r4=observe(s,third,c)
    return {"mode":"synthetic","scenario":"Baseline, mixed balance/price decline, source failure, recovery","reports":[r1,r2,r3,r4]}
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo",action="store_true"); parser.add_argument("--config",type=pathlib.Path)
    parser.add_argument("--state",type=pathlib.Path,default=pathlib.Path("private_state/state.json"))
    parser.add_argument("--cycles",type=int,default=1); parser.add_argument("--report",type=pathlib.Path)
    args=parser.parse_args()
    if args.demo: print(json.dumps(demo(),indent=2)); return 0
    if not args.config or not 1<=args.cycles<=20: parser.error("Provide --config and 1-20 cycles")
    c=config(json.loads(args.config.read_text()))
    # One writer per state file. No network activity occurs until config is validated.
    import fcntl
    args.state.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with open(str(args.state)+".lock","a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        s=json.loads(args.state.read_text()) if args.state.exists() else initial()
        if s.get("version")!=VERSION: raise ValueError("Incompatible state version")
        if s["last_good"] and set(s["last_good"]["rows"])!={a["address"] for a in c["accounts"]}: raise ValueError("Watchlist changed; choose new state")
        key=os.environ.get("COINGECKO_ANALYST_API_KEY")
        status=0
        for i in range(args.cycles):
            s,r=run_cycle(s,c,lambda cfg,slot: collect(cfg,key,slot))
            atomic(args.state,s)
            if args.report: atomic(args.report,r)
            print(json.dumps(r,indent=2 if args.cycles==1 else None),flush=True)
            status=2 if r["decision"]=="BACKOFF" else 0
            if i+1<args.cycles: time.sleep(r["next_seconds"])
        return status
if __name__=="__main__":
    try: raise SystemExit(main())
    except Exception as e: raise SystemExit("Stopped safely ("+type(e).__name__+")")
