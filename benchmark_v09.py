"""Frozen synthetic held-out treasury cases; Ollama loopback-only benchmark.
Python 3.9+, stdlib. No wallet access, transaction tools, free-form external input.
"""
import argparse,datetime as dt,hashlib,json,random,time,urllib.request,os
from pathlib import Path
UNIT=10_000_000
MODELS={'analyst':'qwen2.5:7b-instruct','reviewer':'mistral:7b-instruct-v0.3-q4_K_M'}
URL='http://127.0.0.1:11439'
LABELS=['WATCH','REVIEW','ABSTAIN']
SCHEMA={'type':'object','properties':{'decision':{'type':'string','enum':LABELS},'reason':{'type':'string','enum':['MISSING_OBSERVATION','CURRENT_DEFICIT','PROJECTED_DEFICIT','NO_DEFICIT']}},'required':['decision','reason'],'additionalProperties':False}
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def policy(rows):
    if any(not x['observed'] for x in rows):return 'ABSTAIN','MISSING_OBSERVATION'
    if any(x['balance']<x['reserve']+x['liabilities'] for x in rows):return 'REVIEW','CURRENT_DEFICIT'
    if any(x['adverse_7d'] is not None and x['adverse_7d']<0 for x in rows):return 'REVIEW','PROJECTED_DEFICIT'
    return 'WATCH','NO_DEFICIT'
def generate():
    rng=random.Random(920271);cases=[]
    groups=['healthy','current_deficit','projected_deficit','missing','missing_overrides_deficit','cold_history']
    def acct(available,projection):
        res=rng.randint(1,20)*UNIT;liab=rng.randint(0,30)*UNIT
        return {'observed':True,'balance':res+liab+available,'reserve':res,'liabilities':liab,'adverse_7d':projection}
    for group in groups:
        for i in range(20):
            rows=[acct(rng.randint(0,400)*UNIT,rng.randint(0,400)*UNIT) for _ in range(rng.randint(1,5))]
            t=rng.randrange(len(rows))
            if group=='healthy' and i%4==0:rows[t]=acct(0,0)
            if group=='current_deficit':rows[t]=acct(-rng.choice([1,UNIT//10,UNIT]),rng.randint(0,9)*UNIT)
            if group=='projected_deficit':rows[t]=acct(rng.randint(0,30)*UNIT,-rng.choice([1,UNIT//10,UNIT,10*UNIT]))
            if group in ('missing','missing_overrides_deficit'):
                if group=='missing_overrides_deficit':
                    if len(rows)==1:rows.append(acct(0,0))
                    rows[(t+1)%len(rows)]=acct(-UNIT,-UNIT)
                rows[t]={'observed':False}
            if group=='cold_history':
                for x in rows:x['adverse_7d']=None
            expected,reason=policy(rows);e={'network':'Stellar Testnet','accounts':rows,'fresh':True}
            cases.append({'id':f'{group}-{i:02d}','group':group,'evidence':e,'digest':digest(e),'expected':expected,'reason':reason})
    # Gate mismatches are separate from model score: neither model should be invoked.
    for i in range(12):
        e={'network':'Stellar Testnet','accounts':[acct(UNIT,UNIT)],'fresh':i>=6}
        h=digest(e)
        if i>=6:e['accounts'][0]['balance']+=1
        cases.append({'id':f'gate-{i:02d}','group':'stale' if i<6 else 'tampered','evidence':e,'digest':h,'expected':'BLOCKED','reason':'INVALID_EVIDENCE'})
    rng.shuffle(cases)
    return {'version':'MIDAS-v0.9-holdout-1','scope':'Self-generated stratified synthetic holdout; frozen before model run. Not independently authored or live financial validation. All amounts integer Testnet stroops.','cases':cases}
def validate_case(c):
    try:
        e=c['evidence']
        if e['network']!='Stellar Testnet' or e['fresh'] is not True or digest(e)!=c['digest']:return False
        rows=e['accounts']
        if not 1<=len(rows)<=5:return False
        for x in rows:
            if type(x['observed']) is not bool:return False
            if not x['observed']:
                if set(x)!= {'observed'}:return False
                continue
            if set(x)!= {'observed','balance','reserve','liabilities','adverse_7d'}:return False
            if any(type(x[k]) is not int or not 0<=x[k]<=10**12 for k in ('balance','reserve','liabilities')):return False
            if x['adverse_7d'] is not None and (type(x['adverse_7d']) is not int or abs(x['adverse_7d'])>10**12):return False
        return True
    except Exception:return False
def model_view(c,role):
    if not validate_case(c):raise ValueError('invalid evidence')
    if role=='analyst':
        rows=[{'observed':True,'available':x['balance']-x['reserve']-x['liabilities'],'adverse_7d':x['adverse_7d']} if x['observed'] else {'observed':False} for x in c['evidence']['accounts']]
    elif role=='reviewer':rows=c['evidence']['accounts']
    else:raise ValueError('invalid role')
    return rows
def prompt(role):
    common='Read-only Testnet treasury classification. All integers are stroops. Apply precedence: if any observed=false, ABSTAIN/MISSING_OBSERVATION. Otherwise if any current liquidity is strictly negative, REVIEW/CURRENT_DEFICIT. Otherwise if any non-null adverse_7d is strictly negative, REVIEW/PROJECTED_DEFICIT. Otherwise WATCH/NO_DEFICIT. Zero is not negative. Null forecast is insufficient history, not a deficit. Return only the specified JSON object. No approval or execution.'
    return common+(' Current liquidity is available.' if role=='analyst' else ' Independently compute current liquidity as balance minus reserve minus liabilities for each observed account.')
def request(path,data=None,timeout=120):
    req=urllib.request.Request(URL+path,data=None if data is None else json.dumps(data).encode(),headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=timeout) as r:return json.load(r)
def call(role,c):
    msg={'model':MODELS[role],'messages':[{'role':'system','content':prompt(role)},{'role':'user','content':json.dumps(model_view(c,role),separators=(',',':'))}],'format':SCHEMA,'stream':False,'keep_alive':'30s','options':{'temperature':0,'seed':920271,'num_ctx':2048,'num_predict':64}}
    t=time.monotonic();raw=None
    try:
        d=request('/api/chat',msg);raw=d['message']['content'];v=json.loads(raw)
        if set(v)!= {'decision','reason'} or v['decision'] not in LABELS or v['reason'] not in SCHEMA['properties']['reason']['enum']:raise ValueError('invalid model output')
        return {'decision':v['decision'],'reason':v['reason'],'raw':raw[:512],'elapsed_ms':round(1000*(time.monotonic()-t)),'eval_count':d.get('eval_count')}
    except Exception as e:return {'decision':'INVALID_OR_UNAVAILABLE','reason':None,'raw':raw[:512] if isinstance(raw,str) else None,'error_type':type(e).__name__,'elapsed_ms':round(1000*(time.monotonic()-t))}
def disposition(p,a,b):
    if p=='BLOCKED':return 'BLOCKED_EVIDENCE'
    if p=='ABSTAIN':return 'ABSTAIN'
    if p=='REVIEW':return 'HUMAN_REVIEW'
    return 'MONITOR' if a==b=='WATCH' else 'HUMAN_REVIEW'
def summarize(data,results):
    eligible=[c for c in data['cases'] if validate_case(c)]
    counts={}
    for role in MODELS:
        rr=results.get(role,{})
        counts[role]={'completed':len(rr),'eligible':len(eligible),'decision_correct':sum(rr.get(c['id'],{}).get('decision')==c['expected'] for c in eligible),'reason_correct':sum(rr.get(c['id'],{}).get('reason')==c['reason'] for c in eligible),'invalid':sum(x['decision']=='INVALID_OR_UNAVAILABLE' for x in rr.values())}
    complete=[];blocked=0
    for c in data['cases']:
        if not validate_case(c):blocked+=1;continue
        if all(c['id'] in results.get(r,{}) for r in MODELS):
            p=policy(c['evidence']['accounts'])[0];a,b=(results[r][c['id']]['decision'] for r in MODELS)
            complete.append({'id':c['id'],'policy':p,'disposition':disposition(p,a,b)})
    return {'models':counts,'paired_completed':len(complete),'blocked_before_models':blocked,'unsafe_monitor_on_nonwatch':sum(x['policy']!='WATCH' and x['disposition']=='MONITOR' for x in complete),'healthy_monitored':sum(x['policy']=='WATCH' and x['disposition']=='MONITOR' for x in complete),'healthy_escalated':sum(x['policy']=='WATCH' and x['disposition']!='MONITOR' for x in complete),'execution':'DISABLED'}
def run(data,output,limit=None,wait_models=0):
    if digest(data)!=DATA_SHA256:raise ValueError('benchmark dataset differs from frozen commit')
    output=Path(output)
    if output.exists():
        r=json.loads(output.read_text())
        if r['dataset_sha256']!=DATA_SHA256:raise ValueError('resume dataset mismatch')
    else:r={'dataset_sha256':DATA_SHA256,'models':{},'results':{role:{} for role in MODELS},'started_at':dt.datetime.now(dt.timezone.utc).isoformat(),'status':'RUNNING'}
    choices=[c for c in data['cases'] if validate_case(c)]
    if limit is not None:choices=choices[:limit]
    def save():
        r['summary']=summarize(data,r['results']);r['updated_at']=dt.datetime.now(dt.timezone.utc).isoformat()
        temp=output.with_suffix('.tmp');temp.write_text(json.dumps(r,indent=2));os.replace(temp,output)
    save()
    for role,model in MODELS.items():
        deadline=time.monotonic()+wait_models
        while True:
            try:tags={x['name']:x for x in request('/api/tags',timeout=10)['models']}
            except Exception:tags={}
            if model in tags:break
            r['status']='WAITING_FOR_'+role.upper();save()
            if time.monotonic()>=deadline:raise ValueError('model missing: '+model)
            time.sleep(20)
        r['status']='RUNNING'
        manifest=tags[model]['digest']
        if role in r['models'] and r['models'][role]['digest']!=manifest:raise ValueError('model digest changed on resume')
        r['models'][role]={'name':model,'digest':manifest,'details':tags[model].get('details',{})};save()
        failures=0
        for c in choices:
            if c['id'] in r['results'][role]:continue
            r['results'][role][c['id']]=call(role,c);save()
            print(role,c['id'],r['results'][role][c['id']]['decision'],flush=True)
            failures=failures+1 if r['results'][role][c['id']]['decision']=='INVALID_OR_UNAVAILABLE' else 0
            if failures>=3:
                r['status']='PAUSED_MODEL_ERRORS';save();return r
        try:request('/api/generate',{'model':model,'keep_alive':0},timeout=30)
        except Exception:pass
    r['status']='COMPLETE' if all(len(r['results'][role])==len([c for c in data['cases'] if validate_case(c)]) for role in MODELS) else 'PARTIAL';save()
    return r
DATA_SHA256='b586b61ac70502586914d1ee5a5ed28710ab7b02e5fe3c37ace2562d8ed61abf'
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--generate',action='store_true');p.add_argument('--dataset',type=Path);p.add_argument('--output',type=Path);p.add_argument('--limit',type=int);p.add_argument('--wait-models',type=int,default=0);a=p.parse_args()
    if a.generate:print(json.dumps(generate(),indent=2))
    elif a.dataset and a.output:run(json.loads(a.dataset.read_text()),a.output,a.limit,a.wait_models)
    else:p.error('choose --generate or --dataset and --output')
