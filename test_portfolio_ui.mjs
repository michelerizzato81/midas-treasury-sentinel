import fs from 'node:fs';import vm from 'node:vm';import assert from 'node:assert/strict';
const code=[...fs.readFileSync('index.html','utf8').matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m=>m[1]).find(s=>s.includes("getElementById('portfolioStatus')"));
assert.ok(code);
function element(){return {textContent:'',children:[],listeners:{},replaceChildren(){this.children=[]},appendChild(e){this.children.push(e)},addEventListener(k,f){this.listeners[k]=f}}}
const ids=Object.fromEntries(['portfolioStatus','portfolioRows','portfolioReview','portfolioMarket','portfolioDigest','portfolioRefresh'].map(k=>[k,element()]));
let response={status:'FRESH',analyst:'WATCH',reviewer:'CONCUR',execution:'DISABLED',digest:'abc',evidence:{checked_at:'now',accounts:{a:{status:'OBSERVED',balance:100000000,reserve:10000000,selling_liabilities:0,available:90000000}},forecast:{a:{status:'INSUFFICIENT_HISTORY',days:1}},market:{status:'OBSERVED',last_trade_usd:'0.12'}}};
vm.runInNewContext(code,{document:{getElementById:k=>ids[k],createElement:()=>element()},fetch:async()=>({ok:true,json:async()=>response})});
await new Promise(r=>setImmediate(r));await ids.portfolioRefresh.listeners.click();
assert.match(ids.portfolioStatus.textContent,/FRESH/);assert.equal(ids.portfolioRows.children.length,1);assert.equal(ids.portfolioRows.children[0].children[4].textContent,'9');assert.match(ids.portfolioReview.textContent,/DISABLED/);assert.match(ids.portfolioMarket.textContent,/reference only/);
response={status:'UNAVAILABLE'};await new Promise(r=>setImmediate(r));await ids.portfolioRefresh.listeners.click();
assert.equal(ids.portfolioRows.children.length,0);assert.equal(ids.portfolioStatus.textContent,'UNAVAILABLE');
console.log('PASS: portfolio observation, native units, no valuation, stale content removed (mock DOM).');
