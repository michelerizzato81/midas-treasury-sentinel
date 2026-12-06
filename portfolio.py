#!/usr/bin/env python3
"""Read-only, explicitly scoped multi-asset Solana treasury observation agent."""
from __future__ import annotations
import argparse, datetime as dt, hashlib, json, os, pathlib, re, time
from decimal import Decimal, localcontext
from urllib.parse import urlencode
import sentinel as core

D=Decimal
VERSION="0.3"
TOKEN="TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"
TOKEN_2022="TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb"
USDC="EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
MSOL="mSoLzYCxHdYgdzU16g5QSh3i5K3z3KZK7ytfqcJm7So"
WSOL="So11111111111111111111111111111111111111112"
SYSTEM="11111111111111111111111111111111"
U64=2**64-1
CG_TOKENS="https://pro-api.coingecko.com/api/v3/simple/token_price/solana"
SOURCES=[
 {"name":"Data provided by CoinGecko — native SOL","url":"https://docs.coingecko.com/reference/simple-price"},
 {"name":"Data provided by CoinGecko — mint-specific prices","url":"https://docs.coingecko.com/reference/simple-token-price"},
 {"name":"Solana finalized RPC","url":"https://solana.com/docs/rpc/http/getmultipleaccounts"},
 {"name":"Circle canonical Solana USDC mint","url":"https://developers.circle.com/stablecoins/usdc-contract-addresses"}]
LIMITS=[
 "Only explicitly configured accounts; no owner discovery, staking, debt, LP look-through or complete treasury NAV.",
 "A single finalized slot covers on-chain balances; market-price timestamps differ.",
 "Indicative market valuation is not executable liquidity or proof of ownership.",
 "Runway uses configured monthly expenditure and selected, unfrozen canonical USDC accounts; not a forecast or proof of spendability.",
 "Net balance effects do not identify underlying transfers. No signing, custody, trades or investment recommendations.",
 "Classic SPL accounts only; Token-2022 and wrapped SOL excluded. Native lamports may include locked rent or program-controlled funds."
]
def u64(v):
    v=core.integer(v)
    if v>U64: raise ValueError("Amount exceeds u64")
    return v
def positive(v):
    v=core.dec(v)
    if v<=0 or v.adjusted()<-30 or v.adjusted()>18 or len(v.as_tuple().digits)>35: raise ValueError("Positive value outside supported numeric bounds")
    return v
def fmt(v): return format(v,"f")
def cfg(raw):
    p=core.policy(raw.get("policy",{}))
    concentration=positive(raw.get("max_asset_percent","65"))
    if concentration>100: raise ValueError("Invalid concentration policy")
    minimum=positive(raw.get("minimum_runway_months","6"))
    budget=raw.get("monthly_expense_usd")
    budget=None if budget is None else fmt(positive(budget))
    rows=raw["accounts"]
    if not isinstance(rows,list) or not 1<=len(rows)<=20: raise ValueError("Invalid watchlist size")
    seen=set(); labels=set(); precision={}
    accounts=[]
    for item in rows:
        a=core.public_address(item["address"]); label=item["label"]; kind=item["kind"]
        if a in seen or not isinstance(label,str) or not label or len(label)>120 or label.casefold() in labels: raise ValueError("Duplicate or invalid account")
        seen.add(a); labels.add(label.casefold())
        r={"address":a,"label":label,"kind":kind}
        eligible=item.get("runway_eligible",False)
        if type(eligible) is not bool: raise ValueError("Invalid eligibility flag")
        if kind=="sol":
            if eligible or item.get("mint") is not None: raise ValueError("SOL is not a USDC runway account")
            r.update(asset="SOL",decimals=9,runway_eligible=False)
        elif kind=="spl":
            mint=core.public_address(item["mint"]); decimals=core.integer(item["decimals"])
            if mint==WSOL or mint==a or decimals>18 or (mint==USDC and decimals!=6): raise ValueError("Unsupported mint or precision")
            if mint in precision and precision[mint]!=decimals: raise ValueError("Mint precision mismatch")
            precision[mint]=decimals
            if eligible and (mint!=USDC or not item.get("expected_authority")): raise ValueError("Runway requires canonical USDC and an expected authority")
            r.update(asset=mint,mint=mint,decimals=decimals,runway_eligible=eligible)
            if item.get("expected_authority") is not None: r["expected_authority"]=core.public_address(item["expected_authority"])
        else: raise ValueError("Unknown account kind")
        if item.get("reference"): r["reference"]=str(item["reference"])[:500]
        accounts.append(r)
    if any(r.get("mint") in seen for r in accounts): raise ValueError("Watchlist contains mint account")
    return {"accounts":accounts,"policy":p,"max_asset_percent":fmt(concentration),"minimum_runway_months":fmt(minimum),"monthly_expense_usd":budget}
def identity(c):
    return hashlib.sha256(json.dumps(c,sort_keys=True,separators=(",",":")).encode()).hexdigest()
def decode_account(spec,value):
    if value is None: return {"status":"missing"}
    if not isinstance(value,dict) or value.get("executable") is not False: raise ValueError("Invalid or executable account")
    program=core.public_address(value["owner"]); lamports=u64(value["lamports"])
    if spec["kind"]=="sol":
        # Token account rent or wrapped SOL must never count as a native holding.
        if program in (TOKEN,TOKEN_2022): raise ValueError("Token account configured as SOL")
        return {"status":"observed","raw":str(lamports),"program":program,"state":"native"}
    if program!=TOKEN: raise ValueError("Not a classic SPL token account")
    data=value["data"]
    if not isinstance(data,dict) or data.get("program")!="spl-token" or data["parsed"]["type"]!="account": raise ValueError("Missing or invalid SPL parser")
    info=data["parsed"]["info"]; amount=info["tokenAmount"]
    if info["mint"]!=spec["mint"] or info["isNative"] is not False: raise ValueError("Unexpected token mint or native wrapper")
    authority=core.public_address(info["owner"])
    if spec.get("expected_authority") and authority!=spec["expected_authority"]: raise ValueError("Unexpected token authority")
    if type(amount["decimals"]) is not int or amount["decimals"]!=spec["decimals"]: raise ValueError("Unexpected token decimals")
    raw=amount["amount"]
    if not isinstance(raw,str) or not re.fullmatch(r"[0-9]{1,20}",raw): raise ValueError("Invalid raw amount")
    state=info["state"]
    if state not in ("initialized","frozen"): raise ValueError("Invalid token state")
    delegate=info.get("delegate")
    if delegate is not None: core.public_address(delegate)
    return {"status":"observed","raw":str(u64(int(raw))),"program":program,"authority":authority,"state":state,"delegated":delegate is not None}
def rpc_balances(c,minimum_slot=None,fetch=core.request_json,clock=time.time):
    options={"commitment":"finalized","encoding":"jsonParsed"}
    if minimum_slot is not None: options["minContextSlot"]=core.integer(minimum_slot)
    r=fetch(core.RPC,{"jsonrpc":"2.0","id":1,"method":"getMultipleAccounts","params":[[s["address"] for s in c["accounts"]],options]})
    if r.get("id")!=1 or "error" in r: raise ValueError("RPC rejected request")
    data=r["result"]; slot=core.integer(data["context"]["slot"]); values=data["value"]
    if minimum_slot is not None and slot<minimum_slot: raise ValueError("RPC slot regressed")
    if not isinstance(values,list) or len(values)!=len(c["accounts"]): raise ValueError("RPC result length mismatch")
    rows={}
    for s,v in zip(c["accounts"],values):
        try: rows[s["address"]]=decode_account(s,v)
        except (ValueError,TypeError,KeyError,AttributeError): rows[s["address"]]={"status":"invalid"}
    return {"slot":slot,"balance_at":int(clock()),"rows":rows}
def price_point(p,now):
    if not isinstance(p,dict): return None
    try:
        price=positive(p["usd"]); t=core.integer(p["last_updated_at"])
        if not -30<=now-t<=core.MAX_PRICE_AGE: return None
        return {"usd":fmt(price),"at":t}
    except (ValueError,TypeError,KeyError,ArithmeticError): return None
def cg_prices(c,key,fetch=core.request_json,clock=time.time):
    if not key: raise ValueError("Authorized CoinGecko key required in process environment")
    if os.environ.get("MIDAS_HACKATHON_KEY")=="1" and dt.datetime.now(dt.timezone.utc).date()>dt.date(2026,12,31): raise ValueError("Hackathon key expired")
    assets=sorted({s["asset"] for s in c["accounts"]}); out={}
    headers={"x-cg-pro-api-key":key}
    q={"vs_currencies":"usd","include_last_updated_at":"true","precision":"full"}
    if "SOL" in assets:
        data=fetch(core.CG+"?"+urlencode({**q,"ids":"solana"}),headers=headers)
        out["SOL"]=data.get("solana")
    tokens=[a for a in assets if a!="SOL"]
    if tokens:
        data=fetch(CG_TOKENS+"?"+urlencode({**q,"contract_addresses":",".join(tokens)}),headers=headers)
        for a in tokens: out[a]=data.get(a) # exact case-sensitive Solana mint, never a ticker lookup
    now=int(clock())
    return {a:price_point(out.get(a),now) for a in assets}
def collect(c,key,minimum_slot=None,fetch=core.request_json,clock=time.time):
    b=rpc_balances(c,minimum_slot,fetch,clock)
    prices=cg_prices(c,key,fetch,clock)
    return {"mode":"live",**b,"observed_at":int(clock()),"prices":prices}
def validate(x,c,previous=None):
    if x["mode"] not in ("live","synthetic"): raise ValueError("Invalid observation mode")
    for f in ("slot","balance_at","observed_at"): core.integer(x[f])
    if not 0<=x["observed_at"]-x["balance_at"]<=60: raise ValueError("Balance/price observation gap too large")
    if set(x["rows"])!={s["address"] for s in c["accounts"]} or set(x["prices"])!={s["asset"] for s in c["accounts"]}: raise ValueError("Observation scope mismatch")
    if previous:
        if previous["mode"]!=x["mode"] or x["slot"]<previous["slot"] or x["observed_at"]<previous["observed_at"]: raise ValueError("Incompatible or regressed observation")
        if x["slot"]==previous["slot"] and x["rows"]!=previous["rows"]: raise ValueError("Same-slot account discrepancy")
    for s in c["accounts"]:
        row=x["rows"][s["address"]]
        if row["status"] not in ("observed","missing","invalid"): raise ValueError("Unknown account status")
        if row["status"]=="observed":
            raw=row["raw"]
            if not isinstance(raw,str) or not re.fullmatch(r"[0-9]{1,20}",raw): raise ValueError("Invalid balance")
            u64(int(raw)); core.public_address(row["program"])
            if s["kind"]=="sol":
                if row["program"] in (TOKEN,TOKEN_2022) or row["state"]!="native": raise ValueError("Invalid native account")
            else:
                if row["program"]!=TOKEN or row["state"] not in ("initialized","frozen") or type(row["delegated"]) is not bool: raise ValueError("Invalid SPL account")
                core.public_address(row["authority"])
                if s.get("expected_authority") and row["authority"]!=s["expected_authority"]: raise ValueError("Authority mismatch")
    for a,p in x["prices"].items():
        if p is None: continue
        positive(p["usd"]); t=core.integer(p["at"])
        if not -30<=x["observed_at"]-t<=core.MAX_PRICE_AGE: raise ValueError("Stale/future source")
        old=previous["prices"].get(a) if previous else None
        if old and (t<old["at"] or (t==old["at"] and D(p["usd"])!=D(old["usd"]))): raise ValueError("Price source regressed")
def amount(spec,row):
    return D(row["raw"])/(D(10)**spec["decimals"])
def report(c,x,previous=None):
    validate(x,c,previous)
    with localcontext() as ctx:
        ctx.prec=70
        rows=[]; assets={}; missing=[]; reserve=D(0); reserve_complete=True; reserve_count=0; events=[]
        for s in c["accounts"]:
            addr=s["address"]; a=s["asset"]; row=x["rows"][addr]; p=x["prices"][a]
            d={"account":s["label"],"address":addr,"asset":a,"status":row["status"],"quantity":None,"usd":None}
            if s["runway_eligible"]: reserve_count+=1
            if row["status"]!="observed":
                missing.append(s["label"]+": "+row["status"])
                if s["runway_eligible"]: reserve_complete=False
            else:
                q=amount(s,row)
                d.update(quantity=fmt(q),account_state=row["state"])
                if s["kind"]=="spl":
                    d.update(authority=row["authority"],delegated=row["delegated"])
                if p is None:
                    d["status"]="unpriced"; missing.append(s["label"]+": price unavailable")
                    if s["runway_eligible"]: reserve_complete=False
                else:
                    price=D(p["usd"]); v=q*price; d.update(usd=fmt(v),usd_per_unit=p["usd"],price_at=p["at"])
                    if x["mode"]=="live":
                        d["account_evidence_url"]="https://explorer.solana.com/address/"+addr
                        d["price_evidence_url"]=(core.CG+"?"+urlencode({"ids":"solana","vs_currencies":"usd","include_last_updated_at":"true"}) if a=="SOL" else CG_TOKENS+"?"+urlencode({"contract_addresses":a,"vs_currencies":"usd","include_last_updated_at":"true"}))
                    assets[a]=assets.get(a,D(0))+v
                    if s["runway_eligible"]:
                        if row["state"]=="initialized" and not row["delegated"]: reserve+=v
                        else: events.append({"kind":"runway_account_restricted","account":s["label"]})
                    if previous:
                        old=previous["rows"][addr]; op=previous["prices"][a]
                        if old["status"]=="observed" and op is not None:
                            b=amount(s,old); prior=D(op["usd"])
                            flow=(q-b)*prior; market=q*(price-prior)
                            d.update(net_usd=fmt(v-b*prior),balance_effect_usd=fmt(flow),price_effect_usd=fmt(market))
            if previous:
                old=previous["rows"][addr]
                if old["status"]!=row["status"]: events.append({"kind":"account_availability_changed","account":s["label"],"from":old["status"],"to":row["status"]})
                if old["status"]==row["status"]=="observed" and any(old.get(k)!=row.get(k) for k in ("program","authority","state","delegated")):
                    events.append({"kind":"account_metadata_changed","account":s["label"]})
            rows.append(d)
        subtotal=sum(assets.values(),D(0)); complete=not missing
        allocation=[]
        for a,v in sorted(assets.items()):
            pct=v/subtotal*100 if complete and subtotal>0 else None
            allocation.append({"asset":a,"usd":fmt(v),"percent":fmt(pct) if pct is not None else None})
            if pct is not None and pct>D(c["max_asset_percent"]): events.append({"kind":"concentration_limit","asset":a,"percent":fmt(pct),"threshold_percent":c["max_asset_percent"]})
        months=None
        if reserve_count and reserve_complete and c["monthly_expense_usd"] is not None:
            months=reserve/D(c["monthly_expense_usd"])
            if months<D(c["minimum_runway_months"]): events.append({"kind":"runway_below_policy","months":fmt(months),"threshold_months":c["minimum_runway_months"]})
        if missing: events.append({"kind":"incomplete_valuation","missing":missing})
        return {"version":VERSION,"mode":x["mode"],"decision":"INVESTIGATE" if events else "WATCH","details":rows,"alerts":events,"allocation":allocation,"valuation_complete":complete,"total_usd":fmt(subtotal) if complete else None,"priced_subtotal_usd":fmt(subtotal),"runway":{"eligible_accounts":reserve_count,"eligible_usdc_value_usd":fmt(reserve) if reserve_count and reserve_complete else None,"configured_monthly_expense_usd":c["monthly_expense_usd"],"indicative_months":fmt(months) if months is not None else None},"evidence":{"slot":x["slot"],"balance_at":x["balance_at"],"observed_at":x["observed_at"],"price_timestamps":{a:p["at"] if p else None for a,p in x["prices"].items()},"commitment":"finalized" if x["mode"]=="live" else "synthetic"},"policy":{"max_asset_percent":c["max_asset_percent"],"minimum_runway_months":c["minimum_runway_months"],**c["policy"]},"sources":SOURCES,"limitations":LIMITS}
def initial(c):
    return {"version":VERSION,"scope":identity(c),"last_good":None,"anchor":None,"position_anchors":{},"failures":0,"active_flags":[]}
def step(state,c,x):
    if state["version"]!=VERSION or state["scope"]!=identity(c): raise ValueError("Configuration changed; use a new state file")
    prev=state["last_good"]
    r=report(c,x,prev)
    p=c["policy"]; anchor=state["anchor"]; new_anchor=anchor
    # Incomplete evidence must not advance the last valid portfolio or its event anchor.
    if not r["valuation_complete"]:
        r.update(decision="BACKOFF",reason="Incomplete valuation; retain last complete observation.",next_seconds=min(p["max_backoff_seconds"],p["normal_seconds"]*2**min(state["failures"]+1,10)))
        return {**state,"failures":state["failures"]+1},r
    if anchor:
        ar=report(c,anchor); prior=D(ar["total_usd"]); current=D(r["total_usd"])
        change=(current-prior)/prior*100 if prior else None
        if (change is None and current!=0) or (change is not None and abs(change)>=D(p["threshold_percent"])):
            r["alerts"].append({"kind":"portfolio_drift","anchor_slot":anchor["slot"],"percent":fmt(change) if change is not None else None,"before_usd":fmt(prior),"after_usd":fmt(current)})
            new_anchor=x
    else: new_anchor=x
    position_anchors=dict(state.get("position_anchors",{}))
    threshold=D(p["threshold_percent"])
    for spec in c["accounts"]:
        addr=spec["address"]; a=spec["asset"]; row=x["rows"][addr]
        quantity=amount(spec,row); price=D(x["prices"][a]["usd"])
        for metric,current in (("balance",quantity),("price",price)):
            key=addr+":"+metric; old=position_anchors.get(key)
            if old is None:
                position_anchors[key]={"value":fmt(current),"slot":x["slot"]}
                continue
            before=D(old["value"]); change=(current-before)/before*100 if before else None
            if (change is None and current!=0) or (change is not None and abs(change)>=threshold):
                r["alerts"].append({"kind":"position_drift","account":spec["label"],"metric":metric,"anchor_slot":old["slot"],"percent":fmt(change) if change is not None else None,"before":fmt(before),"after":fmt(current)})
                position_anchors[key]={"value":fmt(current),"slot":x["slot"]}
    if USDC in x["prices"] and abs(D(x["prices"][USDC]["usd"])-1)>D("0.02"):
        r["alerts"].append({"kind":"usdc_price_deviation","asset":USDC,"usd_per_unit":x["prices"][USDC]["usd"],"reference_usd":"1","threshold_percent":"2","reason":"Observed market price deviates from reference; not proof of redemption failure"})
    persistent={"concentration_limit","runway_below_policy","runway_account_restricted","usdc_price_deviation"}
    def key(a): return (a["kind"]+":"+str(a.get("asset",a.get("account",""))))
    active=sorted({key(a) for a in r["alerts"] if a["kind"] in persistent})
    fresh=[a for a in r["alerts"] if a["kind"] not in persistent or key(a) not in state["active_flags"]]
    if state["failures"]: fresh.append({"kind":"source_recovered"})
    r["new_events"]=fresh
    r["decision"]="INVESTIGATE" if fresh else ("BASELINE" if prev is None else "WATCH")
    r["reason"]="New policy or evidence event" if fresh else "No new event"
    r["next_seconds"]=p["rapid_seconds"] if fresh else p["normal_seconds"]
    return {**state,"last_good":x,"anchor":new_anchor,"position_anchors":position_anchors,"failures":0,"active_flags":active},r
def failure(state,c,category):
    n=state["failures"]+1; p=c["policy"]
    return {**state,"failures":n},{"version":VERSION,"mode":"unavailable","decision":"BACKOFF","reason":"Source failure; last complete evidence retained.","category":category,"next_seconds":min(p["max_backoff_seconds"],p["normal_seconds"]*2**min(n,10)),"alerts":[],"limitations":LIMITS}
def synthetic_address(label):
    n=int.from_bytes(hashlib.sha256(("MIDAS synthetic fixture "+label).encode()).digest(),"big")
    chars=core.BASE58
    out=""
    while n:
        n,rem=divmod(n,58); out=chars[rem]+out
    leading=len(hashlib.sha256(("MIDAS synthetic fixture "+label).encode()).digest())-len(hashlib.sha256(("MIDAS synthetic fixture "+label).encode()).digest().lstrip(b"\x00"))
    return core.public_address("1"*leading+out)
def demo_config():
    return cfg({"accounts":[
        {"address":synthetic_address("SOL"),"label":"Synthetic SOL reserve","kind":"sol"},
        {"address":synthetic_address("MSOL"),"label":"Synthetic mSOL holding","kind":"spl","mint":MSOL,"decimals":9},
        {"address":synthetic_address("USDC"),"label":"Synthetic operating USDC","kind":"spl","mint":USDC,"decimals":6,"runway_eligible":True,"expected_authority":synthetic_address("authority")}],
        "monthly_expense_usd":"2000","minimum_runway_months":"6","max_asset_percent":"65"})
def fixture(c,slot=100,sol="100",msol="50",usdc="20000",solprice="100",msolprice="125",usdcprice="1"):
    t=1000+(slot-100)*60
    nums={"SOL":sol,MSOL:msol,USDC:usdc}; quotes={"SOL":solprice,MSOL:msolprice,USDC:usdcprice}
    rows={}
    for s in c["accounts"]:
        row={"status":"observed","raw":str(int(D(nums[s["asset"]])*(10**s["decimals"]))),"program":SYSTEM if s["kind"]=="sol" else TOKEN,"state":"native" if s["kind"]=="sol" else "initialized"}
        if s["kind"]=="spl": row.update(authority=synthetic_address("authority"),delegated=False)
        rows[s["address"]]=row
    prices={a:{"usd":v,"at":t-10} for a,v in quotes.items() if a in {s["asset"] for s in c["accounts"]}}
    return {"mode":"synthetic","slot":slot,"observed_at":t,"balance_at":t,"rows":rows,"prices":prices}
def demo():
    c=demo_config(); state=initial(c); reports=[]
    for x in (fixture(c),fixture(c,101,sol="90",usdc="9000",solprice="90",msolprice="112"),fixture(c,102,sol="90",usdc="9000",solprice="90",msolprice="112"),fixture(c,103,sol="90",usdc="9000",solprice="90",msolprice="112")):
        if x["slot"]==102: x["prices"][USDC]=None
        state,r=step(state,c,x); reports.append(r)
    return {"mode":"synthetic","scenario":"Baseline, mixed loss/runway breach, missing price, recovery","reports":reports}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--demo",action="store_true"); p.add_argument("--config",type=pathlib.Path)
    p.add_argument("--rpc-check",action="store_true"); p.add_argument("--state",type=pathlib.Path,default=pathlib.Path("private_state/portfolio.json"))
    p.add_argument("--report",type=pathlib.Path); p.add_argument("--cycles",type=int,default=1)
    a=p.parse_args()
    if a.demo: print(json.dumps(demo(),indent=2)); return 0
    if not a.config or not 1<=a.cycles<=20: p.error("Supply config and 1–20 cycles")
    c=cfg(json.loads(a.config.read_text()))
    if a.rpc_check:
        b=rpc_balances(c)
        summary={"mode":"live_rpc_only","checked_utc":dt.datetime.now(dt.timezone.utc).isoformat(),"finalized_slot":b["slot"],"accounts":[{"label":s["label"],"kind":s["kind"],"status":b["rows"][s["address"]]["status"],"decimals_validated":s["kind"]=="spl" and b["rows"][s["address"]]["status"]=="observed"} for s in c["accounts"]],"coingecko_tested":False}
        print(json.dumps(summary,indent=2))
        return 0 if all(r["status"]=="observed" for r in b["rows"].values()) else 2
    import fcntl
    a.state.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with open(str(a.state)+".lock","a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        state=json.loads(a.state.read_text()) if a.state.exists() else initial(c)
        if state["version"]!=VERSION or state["scope"]!=identity(c): raise ValueError("Incompatible state")
        key=os.environ.get("COINGECKO_ANALYST_API_KEY")
        if not key: raise ValueError("Authorized key required")
        for i in range(a.cycles):
            try:
                x=collect(c,key,state["last_good"]["slot"] if state["last_good"] else None)
                state,r=step(state,c,x)
            except Exception as e: state,r=failure(state,c,type(e).__name__)
            core.atomic(a.state,state)
            if a.report: core.atomic(a.report,r)
            print(json.dumps(r,indent=2 if a.cycles==1 else None),flush=True)
            if i+1<a.cycles: time.sleep(r["next_seconds"])
        return 2 if r["decision"]=="BACKOFF" else 0
if __name__=="__main__":
    try: raise SystemExit(main())
    except Exception as e: raise SystemExit("Stopped safely ("+type(e).__name__+")")
