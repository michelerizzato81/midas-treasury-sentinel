"""Generate the public synthetic policy-frontier dashboard."""
from decimal import Decimal, localcontext
from fractions import Fraction
import html
import json
from pathlib import Path
import counterfactual as cf
import portfolio as p
ROOT=Path(__file__).resolve().parent

def esc(x):
    return html.escape(str(x),quote=True)
def dec(x,n=2):
    if x is None:return "Unavailable"
    r=Fraction(x)
    with localcontext() as c:
        c.prec=70
        return f"{Decimal(r.numerator)/Decimal(r.denominator):,.{n}f}"
def asset_name(a):
    return "USDC" if a==p.USDC else "mSOL" if a==p.MSOL else a
def money(x):return "$"+dec(x)
def render():
    d=cf.demo()
    assert d["mode"]=="synthetic"
    b=d["baseline"];r=b["runway"];peg=b["usdc_reference"]
    rows=[]
    for a in b["concentration"]:
        rows.append("<tr><th>"+esc(asset_name(a["asset"]))+"</th><td>"+dec(a["share_percent_exact"])+"%</td><td>"+money(a["price_usd"])+"</td><td>"+money(a["price_at_equality_usd_exact"])+"</td><td>"+dec(a["price_change_to_equality_percent_exact"])+"%</td></tr>")
    grid=[]
    for v in cf.VOLATILE_FACTORS:
        cells=[]
        for u in cf.USDC_FACTORS:
            z=next(x for x in b["joint_price_grid"] if x["non_usdc_price_factor"]==v and x["usdc_price_factor"]==u)
            flags=[]
            if z["runway_breach"]:flags.append("Runway")
            if z["concentration_breaches"]:flags.append("Concentration: "+", ".join(asset_name(a) for a in z["concentration_breaches"]))
            if z["usdc_deviation"]:flags.append("USDC deviation")
            cells.append('<td class="'+("breach" if flags else "clear")+'"><strong>'+dec(z["runway_months_exact"])+' mo</strong><small>Scoped value '+money(z["total_usd_exact"])+'</small><small>'+esc("; ".join(flags) if flags else "No modeled breach")+'</small></td>')
        grid.append("<tr><th>"+dec(Fraction(v)*100,0)+"%</th>"+"".join(cells)+"</tr>")
    heads="".join("<th>"+dec(Fraction(v)*100,0)+"%</th>" for v in cf.USDC_FACTORS)
    restrictions="".join("<li>"+esc(z["account"])+": "+("already excluded" if z["status"]=="already_excluded" else "remaining eligible reserve "+money(z["remaining_eligible_value_usd_exact"])+"; "+dec(z["runway_months_exact"])+" months; "+("breach" if z["runway_breach"] else "within policy"))+"</li>" for z in r["single_reserve_restrictions"])
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; connect-src 'none'; base-uri 'none'; form-action 'none'"><title>Treasury Sentinel | Counterfactual policy frontiers</title>
<style>*{{box-sizing:border-box}}body{{margin:0;background:#f4f7fa;color:#17283c;font:16px/1.5 system-ui,sans-serif;overflow-wrap:anywhere}}main{{max-width:1180px;margin:auto;padding:28px 20px 48px}}h1{{font-size:clamp(1.7rem,4vw,2.4rem);line-height:1.15;margin:10px 0}}h2{{font-size:1.15rem;margin:0 0 12px}}.eyebrow{{font-size:.77rem;letter-spacing:.11em;text-transform:uppercase;color:#46617d;font-weight:700}}.muted,small{{color:#4b6177;font-size:.86rem}}section{{background:#fff;border:1px solid #d5dfe8;border-radius:12px;padding:18px;margin:16px 0}}.metrics{{display:grid;grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:10px}}.metric{{border-left:3px solid #6287ad;padding:9px 12px}}.metric strong{{display:block;font-size:1.55rem;font-variant-numeric:tabular-nums}}.scroll{{overflow-x:auto}}table{{border-collapse:collapse;width:100%;font-size:.84rem;font-variant-numeric:tabular-nums}}th,td{{padding:10px;text-align:left;vertical-align:top;border-bottom:1px solid #dce5ed}}thead th{{background:#edf2f7}}td small{{display:block;margin-top:3px}}td.breach{{background:#fff1df}}td.clear{{background:#ecf3f8}}.matrix td{{border:2px solid white;min-width:132px}}code{{font-size:.8rem;overflow-wrap:anywhere}}a{{color:#24558b}}footer{{color:#4b6177;font-size:.86rem}}@media(max-width:600px){{main{{padding:18px 12px}}section{{padding:14px}}.scroll table{{min-width:600px}}}}</style></head>
<body><main><header><p class="eyebrow">MIDAS / Treasury Sentinel / Counterfactual</p><h1>How far are we from a policy breach?</h1><p>Exact conditional frontiers and 25 joint price scenarios generated from a complete synthetic observation. The engine does not predict market prices or recommend trades.</p><p><strong>Synthetic only.</strong> Fixed balances and configured spending; no provider request, wallet, executable liquidity or investment recommendation.</p></header>
<section><h2>Operating-reserve headroom</h2><div class="metrics"><div class="metric"><small>Eligible reserve</small><strong>{money(r["eligible_value_usd_exact"])}</strong></div><div class="metric"><small>Minimum required</small><strong>{money(r["required_reserve_usd_exact"])}</strong></div><div class="metric"><small>Margin</small><strong>{money(r["margin_usd_exact"])}</strong></div><div class="metric"><small>Current / minimum runway</small><strong>{dec(r["runway_months_exact"],1)} / {esc(r["minimum_months"])} mo</strong></div><div class="metric"><small>USDC price at equality</small><strong>{money(r["critical_price_usd_exact"])}</strong></div></div><p>At the stated balance, the runway is strictly below the threshold only below the critical price. The independent USDC reference-deviation policy has inclusive bounds USD {esc(peg["lower_inclusive"])}–{esc(peg["upper_inclusive"])}. A restriction changes reserve eligibility without reducing scoped marked value.</p><h2>Hypothetical reserve restrictions</h2><ul>{restrictions}</ul></section>
<section><h2>Concentration frontiers — one variable at a time</h2><p>Hold all other marked values fixed. Equality is within the configured {esc(b["concentration"][0]["threshold_percent"])}% threshold; a higher allocation is a breach. Displayed numbers are rounded; the report retains exact fractions.</p><div class="scroll"><table><thead><tr><th>Asset</th><th>Current share</th><th>Current USD/unit</th><th>Price at equality</th><th>Price change at equality</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div></section>
<section><h2>Joint price stress — 25 conditional scenarios</h2><p>Rows: all non-USDC price multipliers. Columns: USDC price multiplier. Balances, account eligibility and expense assumptions stay fixed. Each cell reports runway, marked value and modeled policy breaches.</p><div class="scroll"><table class="matrix"><thead><tr><th>Non-USDC / USDC</th>{heads}</tr></thead><tbody>{"".join(grid)}</tbody></table></div><p class="muted">Shaded warm cells have at least one modeled breach. Scenarios have no probabilities or forecast horizon.</p></section>
<section><h2>Fail closed on missing evidence</h2><p>Missing-price test: <strong>{esc(d["missing_evidence"]["status"])}</strong>. No current frontiers are issued from the last complete observation after the gate rejects or suspends evidence.</p><p class="muted">Exact report hash: <code>{esc(b["report_sha256"])}</code>. This identifies a local report, not external authenticity.</p></section>
<footer><p>Reproduce: <code>python3 counterfactual.py --demo</code> and <code>python3 render_counterfactual.py</code>. The optional private runner adds local analysis without changing collection cadence or gateway limits. No newly executed live review.</p><p><a href="https://github.com/michelerizzato81/midas-treasury-sentinel">Code and exact report</a> · <a href="https://michelerizzato81.github.io/midas-reviewer/">MIDAS reviewer portal</a></p></footer></main></body></html>
"""

if __name__=="__main__":
    (ROOT/"docs"/"counterfactual.html").write_text(render(),encoding="utf-8")
