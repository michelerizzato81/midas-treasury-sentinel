#!/usr/bin/env python3
"""Offline side-by-side replay of original and temporal-gated Treasury Sentinel."""
import argparse
import html
import json
from pathlib import Path
from copy import deepcopy
import evidence_gate as gate
import portfolio as p

def replay():
    c=p.demo_config()
    base=p.fixture(c,100)
    missing=p.fixture(c,103)
    missing["prices"][p.USDC]=None
    # The next poll is newer in wall-clock time but the chain slot regresses.
    older=p.fixture(c,102)
    older["observed_at"]=older["balance_at"]=missing["observed_at"]+1
    for quote in older["prices"].values():quote["at"]=older["observed_at"]-10
    recovered=p.fixture(c,104)
    next_good=p.fixture(c,105)
    scenario=[
        ("Baseline",base,base["observed_at"]),
        ("Missing USDC quote",missing,missing["observed_at"]),
        ("Regressed finalized slot",older,older["observed_at"]),
        ("Fresh recovery",recovered,recovered["observed_at"]),
        ("Transport unavailable",None,recovered["observed_at"]+1),
        ("Exact replay after outage",deepcopy(recovered),recovered["observed_at"]+2),
        ("Fresh observation",next_good,next_good["observed_at"]),
    ]
    ordinary=p.initial(c)
    guarded=gate.initial(c)
    rows=[]
    for title,x,t in scenario:
        if x is None:
            ordinary,old=p.failure(ordinary,c,"synthetic_transport_failure")
            guarded,new=gate.unavailable(guarded,c)
        else:
            ordinary,old=p.step(ordinary,c,deepcopy(x))
            guarded,new=gate.advance(guarded,c,x,received_at=t)
        rows.append({
            "event":title,"received_at":t,"incoming_slot":x["slot"] if x else None,
            "original_decision":old["decision"],
            "original_last_complete_slot":ordinary["last_good"]["slot"],
            "guarded_decision":new["decision"],
            "guarded_last_complete_slot":guarded["agent"]["last_good"]["slot"],
            "guarded_last_seen_slot":guarded["watermark"]["slot"],
            "gate_status":new["gate"]["status"],
            "gate_category":new["gate"].get("category"),
            "guarded_next_seconds":new["next_seconds"]
        })
    return {"mode":"synthetic","timeline":rows,
            "limitations":["Illustrative normalized observations; no network or market data.",
                           "Original and guarded agent use the same economic policy.",
                           "The temporal wrapper is supplemental; the original live entry point is unchanged."]}

def render(report):
    if report.get("mode")!="synthetic":
        raise ValueError("Only synthetic review data may be rendered")
    def esc(x):return html.escape("—" if x is None else str(x))
    cards=[]
    for i,r in enumerate(report["timeline"],1):
        a,b=r["original_decision"],r["guarded_decision"]
        difference=a!=b
        cards.append(f'<tr class="{"difference" if difference else ""}"><td>{i}</td>'
                     f'<th scope="row">{esc(r["event"])}</th><td>{esc(r["incoming_slot"])}</td>'
                     f'<td>{esc(a)}<small>complete slot {esc(r["original_last_complete_slot"])}</small></td>'
                     f'<td>{esc(b)}<small>complete slot {esc(r["guarded_last_complete_slot"])}; seen {esc(r["guarded_last_seen_slot"])}</small></td>'
                     f'<td>{esc(r["gate_category"] or r["gate_status"])}</td></tr>')
    return """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Treasury Sentinel | Temporal Evidence Gate</title><style>body{font-family:system-ui,sans-serif;max-width:1080px;margin:40px auto;padding:0 20px;line-height:1.55;background:#f8fafc;color:#172d40}h1{font-size:30px}h2{font-size:20px}.scroll{overflow:auto}table{border-collapse:collapse;width:100%;font-size:14px}td,th{padding:10px;text-align:left;border-bottom:1px solid #d6e0e8}thead th{background:#e2e8f0}small{display:block;color:#465b6b}.difference{background:#fff0d6}.note{border-left:3px solid #596e7c;padding-left:14px}code{overflow-wrap:anywhere}</style><main><h1>Treasury Sentinel — Temporal Evidence Gate</h1><p><strong>Synthetic supplemental review, not live portfolio data.</strong> The original economic agent is unchanged; the wrapper validates the progress of evidence before allowing a recovery decision.</p><h2>Same events, two agents</h2><p>Highlighted rows are observed decision differences in the offline replay.</p><div class="scroll"><table><thead><tr><th>Step</th><th>Observation</th><th>Slot</th><th>Original</th><th>Guarded</th><th>Gate reason</th></tr></thead><tbody>"""+"".join(cards)+"""</tbody></table></div><h2>Reproduce</h2><p><code>python3 review_temporal_gate.py --demo</code><br><code>python3 stress_evidence_gate.py</code><br><code>python3 -m unittest discover -v</code></p><p class="note">The receipt clock and normalized observations must come from a trusted caller. The wrapper does not establish provider authenticity or Solana consensus health. No API credentials, real portfolio, LLM evaluation, trading or transaction. The original live CLI is not replaced.</p></main></html>"""

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo",action="store_true",required=True)
    parser.add_argument("--html",type=Path,help="New local HTML file, never overwrites")
    a=parser.parse_args()
    report=replay()
    if a.html:
        with a.html.open("x",encoding="utf-8") as f:f.write(render(report))
    print(json.dumps(report,indent=2))
if __name__=="__main__":main()
