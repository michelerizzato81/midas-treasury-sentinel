"""Generate an offline, interactive demo exclusively from synthetic portfolio output."""
import html,json,pathlib
from decimal import Decimal
P=pathlib.Path
data=json.loads(P("portfolio_demo.json").read_text())
assert data["mode"]=="synthetic"
names={"SOL":"SOL","mSoLzYCxHdYgdzU16g5QSh3i5K3z3KZK7ytfqcJm7So":"mSOL","EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v":"USDC"}
def e(v): return html.escape(str(v),quote=True)
def n(v,d=2): return "Unavailable" if v is None else format(Decimal(v),f",.{d}f")
def usd(v): return "Unavailable" if v is None else "$"+n(v)
def name(a): return names.get(a,a)
def event(a):
    title=a["kind"].replace("_"," ").title()
    fields=[]
    for k in ("account","asset","metric","months","threshold_months","percent","before_usd","after_usd","from","to","missing","reason"):
        if k not in a: continue
        v=a[k]
        if k=="asset": v=name(v)
        if k in ("months","threshold_months","percent") and v is not None: v=n(v)
        if k in ("before_usd","after_usd") and v is not None: v=usd(v)
        if isinstance(v,list): v="; ".join(v)
        fields.append(k.replace("_"," ")+": "+str(v))
    return "<li><b>"+e(title)+"</b>"+("<span>"+e(" · ".join(fields))+"</span>" if fields else "")+"</li>"
def section(r,i):
    assert r.get("mode") in ("synthetic","unavailable")
    complete=r.get("valuation_complete",False)
    run=r.get("runway") or {}
    months=run.get("indicative_months")
    assets=r.get("allocation",[])
    colors={"SOL":"#8ba4fb","USDC":"#56c7ad","mSOL":"#f1bc72"}
    bar="".join('<div class="slice" style="width:'+e(max(0,min(100,float(a["percent"]))))+'%;background:'+colors.get(name(a["asset"]),"#b9bfd2")+'" title="'+e(name(a["asset"]))+'"></div>' for a in assets if a["percent"] is not None)
    legend="".join('<li><span class="dot" style="background:'+colors.get(name(a["asset"]),"#b9bfd2")+'"></span><b>'+e(name(a["asset"]))+'</b><span>'+e(usd(a["usd"]))+' · '+e(n(a["percent"])+"%" if a["percent"] is not None else "share unavailable")+'</span></li>' for a in assets)
    rows=[]
    for d in r.get("details",[]):
        rows.append("<tr><td>"+e(d["account"])+"<small>"+e(name(d["asset"]))+"</small></td><td>"+e(d["status"])+"</td><td>"+e(n(d.get("quantity"),6))+"</td><td>"+e(usd(d.get("usd")))+"</td><td>"+e(usd(d.get("balance_effect_usd")))+"</td><td>"+e(usd(d.get("price_effect_usd")))+"</td></tr>")
    alerts=r.get("alerts",[])
    events="<ul class='events'>"+("".join(event(a) for a in alerts) if alerts else "<li>No active alert.</li>")+"</ul>"
    evidence=r.get("evidence") or {}
    return '<section id="step'+str(i)+'" class="step '+("active" if i==1 else "")+'"><div class="decision"><span class="eyebrow">AGENT DECISION '+str(i+1)+'/4</span><h2>'+e(r["decision"])+'</h2><p>'+e(r["reason"])+'</p><span class="interval">Next observation · '+e(r["next_seconds"])+'s</span></div><div class="metrics"><article><span>Configured scope value</span><strong>'+e(usd(r.get("total_usd")))+'</strong><small>'+("Complete synthetic valuation" if complete else "Incomplete; previous complete anchor retained")+'</small></article><article><span>Eligible USDC runway</span><strong>'+e(n(months)+" months" if months is not None else "Unavailable")+'</strong><small>Monthly expense assumption: '+e(usd(run.get("configured_monthly_expense_usd")))+'</small></article><article><span>Priced subtotal</span><strong>'+e(usd(r.get("priced_subtotal_usd")))+'</strong><small>Not total NAV when evidence is incomplete</small></article></div><div class="panel"><h3>Asset allocation</h3>'+('<div class="bar">'+bar+'</div>' if complete and bar else '<p class="muted">Allocation percentages suppressed when valuation is incomplete.</p>')+'<ul class="legend">'+legend+'</ul></div><div class="panel"><h3>Policy and evidence events</h3>'+events+'</div><div class="panel"><h3>Position evidence · balance vs. price effect</h3><div class="scroll"><table><thead><tr><th>Position</th><th>Status</th><th>Quantity</th><th>Value USD</th><th>Balance effect</th><th>Price effect</th></tr></thead><tbody>'+''.join(rows)+'</tbody></table></div><p class="muted">Synthetic slot '+e(evidence.get("slot","unavailable"))+' · All amounts and timestamps in this scenario are simulated.</p><details><summary>Inspect structured report</summary><pre>'+e(json.dumps(r,indent=2))+'</pre></details></div></section>'
styles="""*{box-sizing:border-box}body{margin:0;color:#e8eff7;background:#0d1724;font:15px/1.5 system-ui,sans-serif}main{max-width:1180px;margin:auto;padding:34px 24px}header{border-bottom:1px solid #35485f;padding-bottom:18px}h1{font-size:clamp(30px,5vw,47px);letter-spacing:-.05em;line-height:1.1;margin:7px 0}h2{font-size:32px;margin:6px 0}h3{margin:0 0 15px;font-size:18px}.eyebrow{font-size:12px;letter-spacing:.13em;font-weight:700;color:#56c7ad}.muted,small{color:#a7bacd}.notice{border-left:3px solid #f1bc72;background:#213047;padding:12px 16px;margin:20px 0}.notice b{color:#f1bc72}nav{display:flex;flex-wrap:wrap;gap:8px;margin:20px 0}button{background:#1b2b40;color:#e8eff7;font:inherit;border:1px solid #51637c;border-radius:6px;padding:10px 16px;cursor:pointer}button[aria-selected=true]{background:#56c7ad;color:#101f29;font-weight:700}.step{display:none}.step.active{display:block}.decision{position:relative;background:#182a3d;border:1px solid #39556e;padding:22px;border-radius:12px;margin-bottom:14px}.decision p{margin:4px 0 10px}.interval{font-weight:700;color:#56c7ad}.metrics{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}.metrics article,.panel{background:#172536;border:1px solid #34495e;padding:18px;border-radius:10px}.metrics span,.metrics small{display:block}.metrics strong{font-size:clamp(20px,3vw,30px);display:block;margin:7px 0;font-variant-numeric:tabular-nums}.panel{margin-top:14px}.bar{height:13px;border-radius:6px;overflow:hidden;background:#35485f;display:flex}.slice{height:100%}.legend,.events{list-style:none;padding:0;margin:12px 0 0}.legend li{display:flex;align-items:center;gap:10px;padding:7px 0}.legend li span:last-child{margin-left:auto;color:#becddd;font-variant-numeric:tabular-nums}.dot{width:9px;height:9px;border-radius:50%}.events li{border-left:2px solid #f1bc72;padding:7px 12px;margin:9px 0;background:#1e3043}.events span{display:block;color:#a7bacd;font-size:13px}.scroll{overflow-x:auto}table{width:100%;border-collapse:collapse;min-width:720px}td,th{padding:9px;border-bottom:1px solid #34495e;text-align:right;font-size:13px;font-variant-numeric:tabular-nums}th{color:#a7bacd}td:first-child,th:first-child{text-align:left}td small{display:block}details{margin-top:14px}summary{cursor:pointer;color:#56c7ad}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:11px}footer{margin-top:24px;color:#a7bacd;font-size:13px}a{color:#56c7ad}button:focus-visible,summary:focus-visible{outline:2px solid white}@media(max-width:640px){main{padding:22px 14px}.metrics{grid-template-columns:1fr}.metrics strong{font-size:27px}.panel{padding:14px}}"""
labels=["01 Baseline","02 Anomaly","03 Missing price","04 Recovery"]
page='<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>MIDAS Treasury Sentinel v0.3</title><style>'+styles+'</style></head><body><main><header><span class="eyebrow">MIDAS / LONG TAIL AI AGENTS / v0.3</span><h1>Treasury Sentinel</h1><p class="muted">Read-only multi-asset Solana monitoring · grounded operational decisions</p></header><div class="notice"><b>SYNTHETIC SCENARIO</b> — generated by the actual decision engine. No real market values or treasury data.</div><nav aria-label="Demo stages">'+''.join('<button type="button" aria-selected="'+("true" if i==1 else "false")+'" data-step="'+str(i)+'">'+e(label)+'</button>' for i,label in enumerate(labels))+'</nav>'+''.join(section(r,i) for i,r in enumerate(data["reports"]))+'<footer>Live-source design: <a href="https://www.coingecko.com/en/api">Data provided by CoinGecko</a> · <a href="https://solana.com/docs/rpc/http/getmultipleaccounts">Solana finalized RPC</a>. Explicit account scope, not full treasury NAV. No trading or investment recommendations.</footer></main><script>function show(i){document.querySelectorAll("nav button").forEach(x=>x.setAttribute("aria-selected",String(x.dataset.step===String(i))));document.querySelectorAll(".step").forEach(x=>x.classList.toggle("active",x.id==="step"+i))}document.querySelectorAll("nav button").forEach(b=>b.addEventListener("click",()=>show(b.dataset.step)));const selected=new URLSearchParams(location.search).get("step");if(/^[0-3]$/.test(selected||""))show(selected);</script></body></html>'
P("docs").mkdir(exist_ok=True)
P("docs/index.html").write_text(page,encoding="utf-8")
print("Generated demo:",len(data["reports"]),"steps;",len(page),"characters")
