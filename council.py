"""Two independent LLM advisers with deterministic veto. Never signs or submits."""
import argparse,datetime as dt,json,os,subprocess
from pathlib import Path
from portfolio import analyst,independent_review,digest,snapshot
ROOT=Path(__file__).resolve().parent
MODELS={'analyst':'onnx-community/Qwen2.5-0.5B-Instruct','reviewer':'onnx-community/SmolLM2-135M-Instruct-ONNX-MHA'}
def gate(frame):
    try:
        e=frame['evidence']
        if e['network']!='Stellar Testnet' or frame['execution']!='DISABLED' or not 1<=len(e['accounts'])<=20:return 'INVALID'
        for a in e['accounts'].values():
            if a['status'] not in ('OBSERVED','UNAVAILABLE'):return 'INVALID'
            if a['status']=='OBSERVED' and any(type(a[k]) is not int for k in ('balance','reserve','selling_liabilities','available')):return 'INVALID'
        if frame.get('status')=='STALE':return 'STALE'
        if frame['digest']!=digest(e) or independent_review(e,frame['analyst'],frame['digest'])!='CONCUR' or frame['reviewer']!='CONCUR':return 'INVALID'
        return 'VALID'
    except Exception:return 'INVALID'
def facts(frame,role):
    e=frame['evidence'];a=list(e['accounts'].values());f=list(e['forecast'].values());observed=[x for x in a if x['status']=='OBSERVED']
    # Independently calculated representations; neither receives the other's conclusions.
    if role=='analyst':neg=sum(x['available']<0 for x in observed)
    else:neg=sum(x['balance']<x['reserve']+x['selling_liabilities'] for x in observed)
    return {'accounts':len(a),'missing':len(a)-len(observed),'deficits':neg,'projected_deficits':sum(x.get('adverse_7d',0)<0 for x in f),'history_missing':sum(x['status']!='SCENARIO' for x in f)}
def worker(role,rows,script=None):
    script=Path(script or ROOT/'llm/council_worker_baseline.mjs').resolve()
    # No API keys, inherited tokens or arbitrary financial data.
    env={k:os.environ[k] for k in ('PATH','HOME','MIDAS_MODEL_CACHE','LANG','TMPDIR') if k in os.environ}
    try:
        p=subprocess.run(['node',str(script),role],input=json.dumps(rows),text=True,capture_output=True,timeout=240,check=True,env=env)
        data=json.loads(p.stdout)
        if data['role']!=role or data['model']!=MODELS[role] or data['quantization']!='q4' or len(data['weights_sha256'])!=64 or set(x['id'] for x in data['results'])!=set(x['id'] for x in rows) or len(data['results'])!=len(rows):raise ValueError('bad worker response')
        if any(x['label'] not in ('WATCH','REVIEW','ABSTAIN','INVALID','UNAVAILABLE') for x in data['results']):raise ValueError()
        return data
    except Exception:return {'role':role,'model':MODELS[role],'quantization':'q4','weights_sha256':None,'results':[{'id':x['id'],'label':'UNAVAILABLE','raw':None} for x in rows]}
def combine(policy,a,b):
    if policy=='INVALID' or policy=='STALE':return 'BLOCKED_EVIDENCE'
    if policy=='ABSTAIN':return 'ABSTAIN'
    if policy=='REVIEW':return 'HUMAN_REVIEW'
    return 'MONITOR' if a==b==policy=='WATCH' else 'HUMAN_REVIEW'
def council(cases,runner=worker):
    eligible=[(f'case-{i}',c) for i,c in enumerate(cases) if gate(c['frame'])=='VALID']
    workers={role:runner(role,[{'id':k,'facts':facts(c['frame'],role)} for k,c in eligible]) if eligible else {'role':role,'model':MODELS[role],'weights_sha256':None,'results':[]} for role in MODELS}
    results=[]
    for i,c in enumerate(cases):
        frame=c['frame'];g=gate(frame);policy=frame['analyst'] if g=='VALID' else g
        opinions={role:next((x for x in w['results'] if x['id']==f'case-{i}'),{'label':'NOT_INVOKED','raw':None}) for role,w in workers.items()}
        final=combine(policy,opinions['analyst']['label'],opinions['reviewer']['label'])
        results.append({'id':c['id'],'title':c['title'],'source':c['source'],'frame':frame,'evidence_gate':g,'policy':policy,'opinions':opinions,'disposition':final,'execution':'DISABLED','expected_disposition':c.get('expected_disposition')})
    return {'generated_at':dt.datetime.now(dt.timezone.utc).isoformat(),'models':[{k:v for k,v in w.items() if k!='results'} for w in workers.values()],'cases':results,'scope':'Local independent LLM advisory only. Deterministic policy and evidence veto always apply. No execution. Captured snapshots are not live.'}
def load_live():
    f=snapshot()
    if f.get('status') not in ('FRESH','STALE'):raise ValueError('no local portfolio observation')
    return [{'id':'local','title':'Local portfolio observation','source':'Observed Testnet snapshot','frame':f}]
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--cases',type=Path);p.add_argument('--live',action='store_true');p.add_argument('--worker-script',type=Path);a=p.parse_args()
    if bool(a.cases)==a.live:p.error('choose --cases or --live')
    cases=load_live() if a.live else json.loads(a.cases.read_text())
    print(json.dumps(council(cases,lambda role,rows:worker(role,rows,a.worker_script)),indent=2,allow_nan=False))
