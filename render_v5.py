"""Generate v0.5 read-only reviewer dashboard from reproducible synthetic evidence."""
import json,html
from pathlib import Path
from review_bridge import verify_chain
import render_v4
p=Path('index.html');s=p.read_text();e=html.escape
proof=json.loads(Path('AGENT_SOROBAN.json').read_text())
rb=json.loads(Path('AGENT_SOROBAN_READBACK.json').read_text())
lab=json.loads(Path('ATTACK_LAB.json').read_text())
bundle=proof['agent_bundle'];b=bundle['body'];r=b['report']
verified=verify_chain(bundle,rb) and rb['agent_commitment_verified'] is True and rb['state']=='Revoked' and rb['active'] is False
if not verified:raise RuntimeError('invalid bridge evidence')
links=''.join(f'<li>{e(k.title())}: <a href="https://stellar.expert/explorer/testnet/tx/{e(v["hash"])}">ledger {v["ledger"]}</a> · {e(v["status"])}</li>' for k,v in rb['transactions'].items() if k!='prior_upload')
rows=''.join(f'<tr><td>{e(x["case"])}</td><td>{e(str(x["observed"]))}</td><td><span class="pill {"MATCHED" if x["passed"] else "REVIEW"}">{"PASS" if x["passed"] else "FAIL"}</span></td></tr>' for x in lab['cases'])
report=json.dumps(bundle,indent=2)
panel=f'''<section id="review-panel"><div class="sectionbar"><h2>Human review · agent-to-Soroban</h2><span class="livebadge">VERIFIED COMMITMENT</span></div>
<p class="small">Synthetic reserve incident; historic Testnet lifecycle. Reviewer signature in the test was automated with disposable keys, not a human approval. Neither this panel nor the contract moves money.</p>
<div class="grid"><div class="card"><div class="small">Synthetic XLM balance</div><div class="number">9.5</div></div><div class="card"><div class="small">Policy floor</div><div class="number">10</div></div><div class="card"><div class="small">Attestation amount (XLM)</div><div class="number warn">0.5</div></div></div>
<p><strong>Decision:</strong> {e(r['decision'])} · {e(b['proposal']['action'])}</p>
<p><strong>On-chain state:</strong> {e(rb['state'])} (inactive) · readback ledger {rb['ledger']}. <a href="https://stellar.expert/explorer/testnet/contract/{e(rb['contract_id'])}">Inspect registry</a>.</p>
<p class="small" style="overflow-wrap:anywhere">SHA-256: {e(bundle['commitment_sha256'])}</p><ol>{links}</ol>
<details><summary>Inspect full evidence package</summary><pre style="white-space:pre-wrap;overflow-wrap:anywhere">{e(report)}</pre></details>
<div class="query"><h3>Draft an independent review</h3><p class="small">Download an unsigned assessment of this completed historical demo. Not a new approval, not persisted on the server and not sent to Stellar.</p>
<label for="reviewDecision">Assessment</label><select id="reviewDecision"><option value="">Select assessment</option><option value="EVIDENCE_CONSISTENT">Evidence consistent</option><option value="NEEDS_INVESTIGATION">Needs investigation</option><option value="REJECT_EVIDENCE">Reject evidence</option></select>
<label for="reviewReason">Review reason</label><textarea id="reviewReason" rows="3" maxlength="300" style="width:100%;padding:10px;border:1px solid #c6d5d4;border-radius:8px" placeholder="Explain your assessment (no sensitive data)"></textarea>
<button type="button" id="downloadReview" disabled>Download unsigned review</button><p class="small" id="reviewStatus" role="status">Choose an assessment and add a reason.</p></div></section>
<section><div class="sectionbar"><h2>Adversarial scenario lab</h2><span class="livebadge">{lab['passed']}/{lab['total']} expected outcomes</span></div><p class="small">Reproducible, self-authored synthetic tests, not an external audit.</p><div class="tablewrap"><table><thead><tr><th>Scenario</th><th>Observed</th><th>Result</th></tr></thead><tbody>{rows}</tbody></table></div></section>'''
s=s.replace('<div class="tag">v0.4 · TESTNET DEMO</div>','<div class="tag">v0.5 · TESTNET DEMO</div>',1)
s=s.replace('<section id="controlled">',panel+'<section id="controlled">',1)
commit=json.dumps(bundle['commitment_sha256'])
contract=json.dumps(rb['contract_id'])
js='''<script>
{const decision=document.getElementById('reviewDecision'),reason=document.getElementById('reviewReason'),button=document.getElementById('downloadReview'),status=document.getElementById('reviewStatus');
function update(){button.disabled=!(decision.value&&reason.value.trim().length>0);}
decision.addEventListener('change',update);reason.addEventListener('input',update);
button.addEventListener('click',()=>{if(button.disabled)return; const data={schema:'MIDAS_UNSIGNED_HISTORICAL_REVIEW_V1',commitment_sha256:COMMIT,contract:CONTRACT,proposal_id:0,captured_state:'Revoked',assessment:decision.value,reason:reason.value.trim(),created_at:new Date().toISOString(),signed:false,submitted:false};const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='midas-unsigned-review.json';document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),2000);status.textContent='Unsigned local assessment created. No on-chain action requested.';});}
</script>'''.replace('COMMIT',commit).replace('CONTRACT',contract)
s=s.replace('</body>',js+'</body>')
p.write_text(s)
