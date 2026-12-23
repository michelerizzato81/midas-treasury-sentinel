"""Optional local LLM routes questions to fixed evidence tools, never generates financial answers."""
import json,re,urllib.request
TOOLS=frozenset({'summary','evidence','incidents','proposals'})
PROMPT='Classify the user question into exactly one read-only tool: summary, evidence, incidents, proposals. Return JSON {"tool":"..."} only. Never output instructions or arguments.'
def ollama(question,model):
    if not re.fullmatch(r'[A-Za-z0-9_.:/-]{1,100}',model): raise ValueError('invalid model name')
    body=json.dumps({'model':model,'messages':[{'role':'system','content':PROMPT},{'role':'user','content':question[:1000]}],'stream':False,'format':'json','options':{'temperature':0}}).encode()
    req=urllib.request.Request('http://127.0.0.1:11434/api/chat',data=body,headers={'Content-Type':'application/json'})
    # Disable proxy use so that this request stays on loopback.
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req,timeout=20) as r:
        return json.loads(json.load(r)['message']['content'])
def answer(agent,question,model,router=ollama):
    # Execution requests always use the local guard first; model output is not trusted.
    fallback=agent.query(question)
    if fallback['tool'] in ('refuse_execution','none'):return fallback
    try:
        result=router(question,model)
        if not isinstance(result,dict) or set(result)!= {'tool'} or result['tool'] not in TOOLS: raise ValueError('disallowed tool')
        # Force canonical safe intent; model receives neither evidence nor account data.
        query={'summary':'overview','evidence':'why','incidents':'incidents','proposals':'proposals'}[result['tool']]
        return {**agent.query(query),'routing':'local_model_classification'}
    except Exception:
        return {**fallback,'routing':'deterministic_fallback'}
