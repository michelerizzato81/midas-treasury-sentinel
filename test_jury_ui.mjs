import fs from 'node:fs';import vm from 'node:vm';import assert from 'node:assert/strict';
const html=fs.readFileSync('jury.html','utf8');const report=html.match(/<script id="report" type="application\/json">([\s\S]*?)<\/script>/)[1];const js=[...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].at(-1)[1];
function el(){return {textContent:'',children:[],listeners:{},attributes:{},append(...r){this.children.push(...r)},replaceChildren(...r){this.children=r},setAttribute(k,v){this.attributes[k]=v},addEventListener(k,f){this.listeners[k]=f},click(){this.listeners.click?.()}}}
const ids=Object.fromEntries(['report','modelScore','cases','source','caseTitle','facts','models','result','gate','commit','evidence','export'].map(k=>[k,el()]));ids.report.textContent=report;
function flatten(n){return [n.textContent,...n.children.flatMap(flatten)]}
let out=null;
vm.runInNewContext(js,{document:{getElementById:k=>ids[k],createElement:()=>el()},Blob:class{constructor(parts){out=JSON.parse(parts[0])}},URL:{createObjectURL:()=> 'blob:test',revokeObjectURL(){}},setTimeout:f=>f()});
assert.equal(ids.cases.children.length,8);assert.equal(ids.caseTitle.textContent,'Captured Testnet treasury');ids.cases.children[7].click();
assert.ok(flatten(ids.result).includes('BLOCKED EVIDENCE'));assert.ok(flatten(ids.models).includes('NOT_INVOKED'));ids.export.click();assert.equal(out.case.id,'tampered');
ids.cases.children[2].click();assert.ok(flatten(ids.result).includes('HUMAN REVIEW'));assert.ok(flatten(ids.result).includes('Execution: DISABLED'));
console.log('PASS: jury case navigation, evidence veto, deterministic result, local JSON export (mock DOM).');
