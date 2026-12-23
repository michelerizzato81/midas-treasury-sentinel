from sentinel import demo
from html import escape
from pathlib import Path
from collections import Counter
import json
d=demo(); c=Counter(i['status'] for i in d['invoices'])
# Embed only the program's synthetic fixture; no external resources.
payload=json.dumps(d).replace('<','\\u003c')
Path('index.html').write_text('''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>MIDAS | Treasury Sentinel</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f4f6f7;color:#172c35;font:15px system-ui,sans-serif}main{max-width:1080px;margin:auto;padding:28px}header{display:flex;justify-content:space-between;align-items:center;padding:10px 0 30px;border-bottom:1px solid #d5dedf}.brand{font-weight:800;letter-spacing:2px;color:#0f665f}.small{font-size:13px;color:#52666c}h1{font-size:clamp(28px,5vw,46px);margin:32px 0 8px;letter-spacing:-1.6px}h2{font-size:20px;margin-top:0}.tag{border:1px solid #d9b265;background:#fff2d5;color:#79541b;padding:7px 10px;border-radius:20px;font-size:12px;font-weight:700}.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin:26px 0}.card,section{background:white;border:1px solid #dbe3e4;border-radius:14px;padding:20px}.number{font-size:36px;font-weight:700;margin:7px 0}.number.ok{color:#087365}.number.warn{color:#9e5e16}section{margin-bottom:18px}.tablewrap{overflow:auto}table{width:100%;border-collapse:collapse;min-width:560px}th{text-align:left;font-size:12px;color:#52666c;padding:12px 8px;border-bottom:1px solid #dbe3e4}td{padding:14px 8px;border-bottom:1px solid #e8eded}td.amount{font-variant-numeric:tabular-nums;font-weight:650}.pill{display:inline-block;font-size:12px;font-weight:700;padding:5px 9px;border-radius:8px;background:#eef0f1}.MATCHED{background:#e2f5ee;color:#086250}.REVIEW{background:#fff0d6;color:#80520d}.alert{border-left:3px solid #be823a;padding:8px 12px;margin:9px 0;background:#fffbf3}button{border:0;background:#0f665f;color:white;padding:10px 15px;border-radius:8px;font:inherit;cursor:pointer}button:focus-visible{outline:3px solid #137fd4;outline-offset:3px}pre{overflow:auto;padding:16px;background:#edf2f2;border-radius:8px;font-size:12px}footer{font-size:12px;color:#52666c;margin:24px 0}@media(max-width:600px){main{padding:16px}.grid{grid-template-columns:1fr;gap:8px}.card{padding:14px}.number{font-size:26px}header{align-items:flex-start;gap:10px}}
</style></head><body><main>
<header><div class="brand">MIDAS <div class="small">STELLAR TREASURY SENTINEL</div></div><div class="tag">SYNTHETIC DEMO</div></header>
<h1>Reconcile payments. Inspect exceptions.</h1><p class="small">Treasury operations · read-only · no signing or fund movement</p>
<div class="grid"><div class="card"><div class="small">Matched invoices</div><div class="number ok" id="matched"></div></div><div class="card"><div class="small">Require review</div><div class="number warn" id="review"></div></div><div class="card"><div class="small">Open in this evidence set</div><div class="number" id="open"></div></div></div>
<section><h2>Invoice reconciliation</h2><div class="tablewrap"><table><thead><tr><th>Reference</th><th>Purpose</th><th>Amount</th><th>Decision</th><th>Evidence</th></tr></thead><tbody id="rows"></tbody></table></div></section>
<section><h2>Exceptions</h2><div id="alerts"></div><p><strong>Next action:</strong> <span id="action"></span></p><button id="toggle" aria-expanded="false">Inspect structured evidence</button><pre id="raw" hidden></pre></section>
<footer>Illustrative invoices, issuers and operation IDs, not real balances or payments. A match is based on the configured recipient, exact issuer, amount and memo. No proof of legal settlement. Live testnet verification pending.</footer>
</main><script type="application/json" id="report">'''+payload+'''</script><script>
const report=JSON.parse(document.getElementById('report').textContent);
const el=id=>document.getElementById(id);
for(const [id,status] of [['matched','MATCHED'],['review','REVIEW'],['open','OPEN']])el(id).textContent=report.invoices.filter(x=>x.status===status).length;
for(const i of report.invoices){const tr=document.createElement('tr');for(const [v,cls] of [[i.memo,''],[i.description,''],[i.amount+' '+i.asset.split(':')[0],'amount'],[i.status,'pill '+i.status],[i.evidence.map(e=>'#'+e.operation_id).join(', ')||'—','']]){const td=document.createElement('td');if(cls.includes('pill')){const s=document.createElement('span');s.className=cls;s.textContent=v;td.append(s)}else{td.className=cls;td.textContent=v}tr.append(td)}el('rows').append(tr)}
for(const a of report.alerts){const div=document.createElement('div');div.className='alert';div.textContent=a.kind.replaceAll('_',' ')+' · '+(a.invoice||'operation '+a.id);el('alerts').append(div)}
el('action').textContent=report.next_action;el('raw').textContent=JSON.stringify(report,null,2);el('toggle').onclick=()=>{el('raw').hidden=!el('raw').hidden;el('toggle').setAttribute('aria-expanded',String(!el('raw').hidden));el('toggle').textContent=el('raw').hidden?'Inspect structured evidence':'Hide structured evidence'};
</script></body></html>''',encoding='utf-8')
