"""Build the public, synthetic-only cross-session mission timeline."""
import html
import json
from pathlib import Path
import mission_memory as memory

ROOT=Path(__file__).resolve().parent

def esc(x):
    return html.escape(str(x),quote=True)

def label(x):
    return esc(str(x).replace("_"," "))

def render():
    d=memory.demo()
    if d["mode"]!="synthetic":raise ValueError("Synthetic demo required")
    sessions=[]
    for s in d["sessions"]:
        rows=[]
        for r in d["timeline"]:
            if r["session"]!=s["session"]:continue
            tr="; ".join(t["event"].replace("_"," ")+((": "+t["kind"].replace("_"," ")) if "kind" in t else "") for t in r["transitions"]) or "No lifecycle transition"
            incidents="; ".join(t["kind"].replace("_"," ")+": "+t["status"]+" (since entry "+str(t["opened_cycle"])+")" for t in r["open_incidents"]) or "None"
            cells=(r["sequence"],label(r["core_decision"]),label(r["disposition"]),
                   label(r["gate_status"])+(("<br><small>"+label(r["gate_category"])+"</small>") if r["gate_category"] else ""),
                   label(r["runway_goal"]),esc(tr),esc(incidents))
            rows.append("<tr>"+"".join("<td>"+str(x)+"</td>" for x in cells)+"</tr>")
        note="Early restart refused before any source call." if s["early_restart_blocked"] else "Opened from the previous verified journal head." if s["resumed_entries"] else "New private synthetic journal."
        sessions.append(f'<section><h2>Session {s["session"]} — {s["completed"]} decisions</h2><p>{esc(note)} Entries already present: {s["resumed_entries"]}.</p><div class="scroll"><table><thead><tr><th>Entry</th><th>Core</th><th>Mission</th><th>Evidence</th><th>Runway goal</th><th>Lifecycle</th><th>Open incidents</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div><p class="muted">Committed head: <code>{esc(s["head_sha256"])}</code></p></section>')
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; connect-src 'none'; base-uri 'none'; form-action 'none'"><title>Treasury Sentinel | Cross-session Mission Memory</title>
<style>*{{box-sizing:border-box}}body{{margin:0;background:#f4f7fa;color:#17283c;font:16px/1.6 system-ui,sans-serif;overflow-wrap:anywhere}}main{{max-width:1180px;margin:auto;padding:24px 20px 48px}}h1{{font-size:clamp(1.7rem,4vw,2.4rem);line-height:1.15;margin:10px 0}}h2{{font-size:1.2rem;margin:0 0 8px}}.eyebrow{{font-size:.77rem;letter-spacing:.11em;text-transform:uppercase;color:#46617d;font-weight:700}}.muted,small{{color:#4b6177;font-size:.86rem}}section{{background:#fff;border:1px solid #d5dfe8;border-radius:12px;padding:18px;margin:16px 0}}.metrics{{display:grid;grid-template-columns:repeat(auto-fit,minmax(125px,1fr));gap:12px}}.metric{{border-left:3px solid #6287ad;padding:9px 12px}}.metric strong{{display:block;font-size:1.8rem}}.scroll{{overflow-x:auto}}table{{border-collapse:collapse;width:100%;font-size:.83rem}}th,td{{padding:8px;vertical-align:top;text-align:left;border-bottom:1px solid #dce5ed}}th{{background:#edf2f7}}code{{font-size:.8rem;overflow-wrap:anywhere}}a{{color:#24558b}}footer{{color:#4b6177;font-size:.86rem}}@media(max-width:600px){{main{{padding:18px 12px}}section{{padding:14px}}table{{min-width:730px}}}}</style></head>
<body><main><header><p class="eyebrow">MIDAS / Treasury Sentinel / Mission Memory</p><h1>Restart the agent. Keep the incident.</h1><p>Three separate synthetic sessions reconstruct the temporal gate and mission state from an atomic private SQLite journal. The demonstration uses the existing bounded review, not a new live service.</p><p><strong>Synthetic only.</strong> No wallet, market requests or financial actions.</p></header>
<section class="metrics"><div class="metric"><strong>{d["final"]["sessions_with_entries"]}</strong>Sessions</div><div class="metric"><strong>{d["final"]["entries"]}</strong>Committed decisions</div><div class="metric"><strong>1</strong>Early restart blocked</div><div class="metric"><strong>1</strong>Regressed slot refused after reopening</div></section>
{"".join(sessions)}
<section><h2>Reconstruction and integrity</h2><p>The journal replays each saved normalized observation through the temporal gate and mission logic. It checks the complete structured decision, checkpoint digest and previous-entry hash before resuming. Policy backoff survives reopening. Only committed records can be recovered; local clock and source assertions remain trusted inputs.</p><p>Final committed head: <code>{esc(d["final"]["head_sha256"])}</code></p><p>Hash linking is not a digital signature or external attestation. A separately retained exact head can detect rollback to a different head; a party controlling the entire store and anchor can rewrite them. The file is private, bounded to 256 entries and bound to the exact configuration, mode and engine source. No automatic reset or migration.</p></section>
<footer><p>Reproduce with <code>python3 mission_memory.py --demo</code> and <code>python3 render_memory_review.py</code>. The live-compatible opt-in path was tested using injected sources only. Existing provider authorization and limits remain unchanged.</p><p><a href="https://github.com/michelerizzato81/midas-treasury-sentinel">Code and reports</a> · <a href="https://michelerizzato81.github.io/midas-treasury-sentinel/docs/mission-review.html">Interactive mission replay</a></p></footer></main></body></html>
"""

if __name__=="__main__":
    (ROOT/"docs"/"mission-memory.html").write_text(render(),encoding="utf-8")
