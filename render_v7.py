"""Generate read-only wallet monitor dashboard."""
from pathlib import Path
import render_v6
p=Path('index.html');s=p.read_text()
panel='''<section id="portfolio"><div class="sectionbar"><h2>Live Testnet portfolio</h2><span class="tag">NATIVE XLM · READ-ONLY</span></div>
<p class="small">Observed classic-account balance, reserve estimate and selling liabilities in Testnet XLM. Excludes fees and issued assets. Non-atomic account snapshots; no economic value.</p>
<p id="portfolioStatus" role="status">Loading portfolio…</p>
<div class="tablewrap"><table><thead><tr><th>Account</th><th>Balance XLM</th><th>Reserve XLM</th><th>Selling liabilities XLM</th><th>Available XLM*</th><th>7d adverse scenario</th></tr></thead><tbody id="portfolioRows"></tbody></table></div>
<p class="small">*Estimated native liquidity before transaction fees. Forecast requires eight consecutive daily observations; extrapolation, not a probability.</p>
<h3>Independent policy review</h3><p id="portfolioReview">Awaiting observations</p><p id="portfolioDigest" class="small"></p>
<h3>External market context</h3><p id="portfolioMarket">Awaiting market observation</p><p class="small">Kraken public XLM/USD last trade, not a Testnet valuation; trade timestamp unavailable.</p>
<button type="button" id="portfolioRefresh">Refresh portfolio</button></section>'''
js='''<script>
{const h=document.getElementById('portfolioStatus'),r=document.getElementById('portfolioRows'),v=document.getElementById('portfolioReview'),m=document.getElementById('portfolioMarket'),g=document.getElementById('portfolioDigest'),b=document.getElementById('portfolioRefresh');const xlm=n=>typeof n==='number'?(n/10000000).toLocaleString('en-US',{maximumFractionDigits:7}):'—';
function row(values){const tr=document.createElement('tr');for(const value of values){const td=document.createElement('td');td.textContent=value;tr.appendChild(td);}r.appendChild(tr);}
async function refresh(){if(b.disabled)return;b.disabled=true;r.replaceChildren();v.textContent='Awaiting observations';m.textContent='Awaiting market observation';g.textContent='';try{const t=await fetch('/api/portfolio',{cache:'no-store'});if(!t.ok)throw Error('HTTP');const d=await t.json();h.textContent=d.status;if(d.status!=='FRESH'&&d.status!=='STALE')return;const e=d.evidence;h.textContent=d.status+' · '+e.checked_at;for(const [label,a] of Object.entries(e.accounts)){const f=e.forecast[label];row([label+' · '+a.status,xlm(a.balance),xlm(a.reserve),xlm(a.selling_liabilities),xlm(a.available),f.status==='SCENARIO'?xlm(f.adverse_7d):f.status+(f.days?' ('+f.days+'/8 days)':'')]);}v.textContent=d.analyst+' / reviewer: '+d.reviewer+' / execution: '+d.execution;g.textContent='Evidence SHA-256: '+d.digest;m.textContent=e.market.status==='OBSERVED'?'USD '+e.market.last_trade_usd+' per XLM · reference only':e.market.status;}catch{h.textContent='Portfolio unavailable';r.replaceChildren();v.textContent='Unavailable';m.textContent='Unavailable';g.textContent='';}finally{b.disabled=false;}}b.addEventListener('click',refresh);refresh();}
</script>'''
s=s.replace('v0.6 · TESTNET DEMO','v0.7 · TESTNET DEMO',1).replace('<section id="stress">',panel+'<section id="stress">',1).replace('</body>',js+'</body>')
p.write_text(s)
