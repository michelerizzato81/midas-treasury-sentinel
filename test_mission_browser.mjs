import fs from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import {pathToFileURL} from "node:url";
import {spawn} from "node:child_process";
import assert from "node:assert/strict";
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
async function until(fn,timeout=20000){const t=Date.now();while(Date.now()-t<timeout){try{const x=await fn();if(x)return x}catch{}await sleep(100)}throw Error("Readiness timeout")}
const profile=await fs.mkdtemp(path.join(os.tmpdir(),"midas-mission-browser-"));
const chrome=spawn(process.env.CHROME_BIN||"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",["--headless","--disable-gpu","--disable-background-networking","--no-first-run","--no-default-browser-check","--remote-debugging-port=0","--user-data-dir="+profile,"about:blank"],{stdio:"ignore"});
let ws;
try{
 const portInfo=await until(async()=>await fs.readFile(path.join(profile,"DevToolsActivePort"),"utf8"));
 const dbg=Number(portInfo.split("\n")[0]);
 const page=await until(async()=>{const l=await(await fetch("http://127.0.0.1:"+dbg+"/json/list")).json();return l.find(x=>x.type==="page"&&x.webSocketDebuggerUrl)});
 ws=new WebSocket(page.webSocketDebuggerUrl);
 await new Promise((resolve,reject)=>{ws.addEventListener("open",resolve,{once:true});ws.addEventListener("error",reject,{once:true})});
 let seq=0;const pending=new Map(),network=[];
 ws.addEventListener("message",e=>{const m=JSON.parse(e.data);if(m.id&&pending.has(m.id)){const p=pending.get(m.id);pending.delete(m.id);m.error?p.reject(Error(m.error.message)):p.resolve(m.result)}else if(m.method==="Network.requestWillBeSent"&&/^https?:/.test(m.params.request.url))network.push(m.params.request.url)});
 const cdp=(method,params={})=>new Promise((resolve,reject)=>{const id=++seq;pending.set(id,{resolve,reject});ws.send(JSON.stringify({id,method,params}))});
 const js=async(expression)=>{const r=await cdp("Runtime.evaluate",{expression,returnByValue:true,awaitPromise:true});if(r.exceptionDetails)throw Error("Page JS failed: "+JSON.stringify(r.exceptionDetails));return r.result.value};
 await cdp("Page.enable");await cdp("Network.enable");
 const results=[];
 const html=path.resolve(process.argv[2]||"docs/mission-review.html");
 for(const [label,width,height,mobile] of [["desktop",1440,1000,false],["mobile",390,844,true]]){
  await cdp("Emulation.setDeviceMetricsOverride",{width,height,deviceScaleFactor:1,mobile,screenWidth:width,screenHeight:height});
  await cdp("Page.navigate",{url:pathToFileURL(html).href});
  await until(async()=>await js('document.querySelectorAll("#steps button").length===8'));
  const r=await js(`(()=>{
   const d=JSON.parse(document.getElementById("data").textContent),$=id=>document.getElementById(id);
   const get=id=>$(id).textContent,fail=[];let checks=0,toolResults=0;
   const check=(name,ok)=>{checks++;if(!ok)fail.push(name)};
   const clean=s=>String(s).replace(/_/g," ");
   check("default persistent WATCH",get("core")==="WATCH"&&get("mission")==="OPERATOR REVIEW");
   for(const [i,x] of d.cycles.entries()){
    const btn=$("steps").children[i];btn.click();
    check("selected "+i,btn.getAttribute("aria-pressed")==="true"&&$("steps").querySelectorAll('[aria-pressed="true"]').length===1);
    check("core "+i,get("core")===x.decision);
    check("mission "+i,get("mission")===clean(x.disposition));
    check("interval "+i,get("interval")===x.next_seconds+" s");
    check("runway "+i,get("runway")===(x.runway&&x.runway.indicative_months!==null?Number(x.runway.indicative_months).toFixed(2)+" months · "+clean(x.runway_goal):clean(x.runway_goal)));
    check("gate "+i,get("gate")===clean(x.gate_status)+(x.gate_category?" · "+clean(x.gate_category):""));
    check("tool count "+i,get("calls")===x.executed.length+" / 6");
    check("hash "+i,get("report-hash")===x.report_sha256);
    check("incident count "+i,$("incidents").children.length===Math.max(1,x.open_incidents.length));
    check("transitions "+i,$("transitions").children.length===Math.max(1,x.transitions.length));
    check("deferred "+i,$("deferred").children.length===Math.max(1,x.not_executed.length));
    const details=[...$("tools").children];
    check("details count "+i,details.length===x.executed.length);
    for(const [j,t] of x.executed.entries()){
     const el=details[j];el.querySelector("summary").click();
     check("tool expanded "+i+"/"+j,el.open);
     check("tool exact "+i+"/"+j,el.querySelector("pre").textContent===JSON.stringify(t.result,null,2));
     toolResults++;
    }
    check("no overflow "+i,document.documentElement.scrollWidth<=document.documentElement.clientWidth+1);
    if(!x.evidence_complete)check("no stale runway "+i,get("runway")==="unknown");
   }
   $("steps").children[2].click();
   return {checks,toolResults,fail,cycles:d.cycles.length,viewport:[innerWidth,innerHeight],no_overflow:document.documentElement.scrollWidth<=document.documentElement.clientWidth+1};
  })()`);
  assert.equal(r.cycles,8);assert.equal(r.toolResults,32);assert.equal(r.viewport[0],width);assert.equal(r.no_overflow,true);assert.deepEqual(r.fail,[]);
  const ss=await cdp("Page.captureScreenshot",{format:"png",fromSurface:true,captureBeyondViewport:false});
  await fs.writeFile("mission-"+label+".png",Buffer.from(ss.data,"base64"));
  delete r.fail;results.push({label,...r});console.log(label,JSON.stringify(r));
 }
 assert.deepEqual(network,[]);
 await fs.writeFile("MISSION_BROWSER_AUDIT.json",JSON.stringify({scope:"built-in synthetic mission replay; isolated Chrome",results,checks_passed:results.reduce((a,x)=>a+x.checks,0),external_http_requests:network.length,all_passed:true},null,2)+"\n");
 console.log("Browser verification passed; external HTTP requests: "+network.length);
}finally{
 if(ws)ws.close();chrome.kill("SIGTERM");await sleep(500);
 await fs.rm(profile,{recursive:true,force:true}).catch(()=>{});
}
