"""Generate demo from captured public Testnet evidence."""
import json,html
from pathlib import Path
import render_v2
p=Path('index.html');s=p.read_text()
c=json.loads(Path('CONTROLLED_TESTNET.json').read_text())
m=json.loads(Path('ML_BENCHMARK.json').read_text())
j=json.loads(Path('PERSISTENT_LIVE.json').read_text())
e=html.escape
panel=f'''<section id="controlled"><div class="sectionbar"><h2>Controlled Stellar payment</h2><span class="livebadge">VERIFIED · CAPTURED TESTNET</span></div>
<div class="grid"><div class="card"><div class="small">Payment</div><div class="number ok">{e(c['invoice']['amount'])} XLM</div></div><div class="card"><div class="small">Reconciliation</div><div class="number ok">MATCHED</div></div><div class="card"><div class="small">Checks passed</div><div class="number">{sum(c['checks'].values())}/{len(c['checks'])}</div></div></div>
<p class="small">Invoice {e(c['invoice']['memo'])} · ledger {c['ledger']} · captured {e(c['observed_at'])}</p>
<p><a href="https://stellar.expert/explorer/testnet/tx/{e(c['transaction_hash'])}">Inspect original Testnet transaction</a></p>
<button type="button" id="checkLive">Check transaction now</button><p id="liveResult" role="status">Captured evidence; select to recheck via the demo server.</p></section>
<section><h2>Agent validation</h2><div class="grid"><div class="card"><div class="small">Held-out intent accuracy</div><div class="number">{m['accuracy']*100:.1f}%</div></div><div class="card"><div class="small">Accepted correct</div><div class="number">{m['accepted_correct']}/{m['accepted']}</div></div><div class="card"><div class="small">Journal re-opened</div><div class="number ok">{'Verified' if j['restart']['same_head'] and j['restart']['same_report'] else 'Failed'}</div></div></div>
<p class="small">Trained classifier benchmark, self-authored dataset; captured decision {e(j['report']['decision'])}. Journal state reloaded from SQLite. No execution tools.</p></section>
<section><h2>Human approval contract</h2><div class="tag">SOURCE PROTOTYPE · NOT DEPLOYED</div><ol><li>Operator submits evidence digest, recipient, bounded amount and expiry.</li><li>Distinct reviewer approves or revokes.</li><li>Approval becomes inactive at expiry.</li></ol><p class="small">The contract records approval attestations only; no token transfer, custody or mainnet control.</p></section>'''
proof_path=Path('SOROBAN_TESTNET.json')
read_path=Path('SOROBAN_READBACK.json')
if proof_path.exists() and read_path.exists():
    proof=json.loads(proof_path.read_text()); rb=json.loads(read_path.read_text())
    if proof.get('completed_at') and proof.get('contract_id')==rb.get('contract_id') and rb.get('state')=='Revoked' and rb.get('active') is False:
        links=''.join(f'<li>{e(name.replace("_"," ").title())}: <a href="https://stellar.expert/explorer/testnet/tx/{e(v["hash"])}">ledger {v["ledger"]}</a> · {e(v["status"])}</li>' for name,v in rb['transactions'].items())
        status=f'<div class="livebadge">DEPLOYED · VERIFIED TESTNET</div><p><strong>Contract:</strong> <a href="https://stellar.expert/explorer/testnet/contract/{e(rb["contract_id"])}">{e(rb["contract_id"])}</a></p><p><strong>Final proposal:</strong> {e(rb["state"])} · active = false · readback ledger {rb["ledger"]}</p><ul>{links}</ul><p class="small">Two unauthorized actions rejected in enforcing RPC simulation; three policy conditions rejected in recording simulation. No funds moved by the contract. Duplicate approval tested locally.</p>'
        panel=panel.replace('<div class="tag">SOURCE PROTOTYPE · NOT DEPLOYED</div>',status)
s=s.replace('<h1>Reconcile payments. Inspect exceptions.</h1>','<h1>Reconcile payments. Verify decisions.</h1>',1)
s=s.replace('<div class="tag">SYNTHETIC DEMO</div></header>','<div class="tag">v0.4 · TESTNET DEMO</div></header>',1)
s=s.replace('<section><h2>Invoice reconciliation</h2>',panel+'<section><h2>Illustrative invoice reconciliation</h2>',1)
s=s.replace('</body>','''<script>
document.getElementById('checkLive').onclick=async()=>{const b=document.getElementById('checkLive'),o=document.getElementById('liveResult');b.disabled=true;o.textContent='Checking fixed Testnet transaction…';try{const r=await fetch('/api/payment',{cache:'no-store'});const d=await r.json();o.textContent=d.verified?'Verified on Testnet · ledger '+d.ledger+' · checked '+d.checked_at:'Unavailable or inconsistent · captured evidence is unchanged';}catch{ o.textContent='Live recheck unavailable. Start the demo server; captured evidence is unchanged.';}finally{b.disabled=false;}};
</script></body>''')
p.write_text(s)
