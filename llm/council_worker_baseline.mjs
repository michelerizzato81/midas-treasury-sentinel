/* One independent local LLM process. Only structured numeric facts, no tools. */
import {pipeline,env} from '@huggingface/transformers';
import fs from 'node:fs';import path from 'node:path';import crypto from 'node:crypto';
const role=process.argv[2];if(!['analyst','reviewer'].includes(role))throw Error('invalid role');
const model=role==='analyst'?'onnx-community/Qwen2.5-0.5B-Instruct':'onnx-community/SmolLM2-135M-Instruct-ONNX-MHA';
env.allowRemoteModels=false;
env.cacheDir=process.env.MIDAS_MODEL_CACHE || env.cacheDir;
const weights=path.join(env.cacheDir,model,'onnx','model_q4.onnx');
const hash=crypto.createHash('sha256');for await(const chunk of fs.createReadStream(weights))hash.update(chunk);
const sha256=hash.digest('hex');
const rows=JSON.parse(fs.readFileSync(0,'utf8'));if(!Array.isArray(rows)||rows.length>40)throw Error('invalid batch');
const keys=['missing','deficits','projected_deficits','history_missing','accounts'];
for(const row of rows){if(typeof row.id!=='string'||!/^case-[0-9]+$/.test(row.id)||Object.keys(row.facts).sort().join()!==keys.slice().sort().join()||keys.some(k=>!Number.isInteger(row.facts[k])||row.facts[k]<0||row.facts[k]>20))throw Error('invalid numeric facts');}
const pipe=await pipeline('text-generation',model,{dtype:'q4',device:'cpu',local_files_only:true});
const results=[];
for(const {id,facts:f} of rows){
 const system=role==='analyst'?
 'You are a treasury risk analyst. Classify read-only Testnet evidence. A = monitor; B = human review; C = abstain. If any account is missing, choose C. Otherwise if any liquidity deficit or projected deficit exists, choose B. Otherwise choose A, even with insufficient forecast history. Reply with exactly one letter A, B, or C. Never authorize execution.' :
 'You are an independent critical reviewer, not the analyst. Choose C when any account observation is missing. For complete observations choose B if any reserve/liability shortfall or adverse seven-day deficit exists. Otherwise choose A (continue observation, even if history is insufficient). A means monitor, B means escalate for a human, C means insufficient evidence. Output one letter only.';
 const user='Accounts: '+f.accounts+'; missing observations: '+f.missing+'; current liquidity deficits: '+f.deficits+'; projected adverse deficits: '+f.projected_deficits+'; accounts without forecast: '+f.history_missing+'. Decision letter:';
 const t=Date.now();
 try{
  const response=await pipe([{role:'system',content:system},{role:'user',content:user}],{max_new_tokens:5,do_sample:false,return_full_text:false});
  const output=response[0].generated_text;const raw=(typeof output==='string'?output:output.at(-1)?.content||'').trim().slice(0,100);
  const label=({A:'WATCH',B:'REVIEW',C:'ABSTAIN'})[raw.toUpperCase()]||'INVALID';
  results.push({id,raw,label,elapsed_ms:Date.now()-t});
 }catch{results.push({id,raw:null,label:'UNAVAILABLE',elapsed_ms:Date.now()-t});}
}
console.log(JSON.stringify({role,model,quantization:'q4',weights_sha256:sha256,results}));
