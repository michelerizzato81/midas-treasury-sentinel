"""Public captured observation and clearly labelled self-authored demo fixtures."""
import copy,json
from pathlib import Path
from portfolio import analyst,digest,independent_review,UNIT
ROOT=Path(__file__).resolve().parent
def synth(available=500,changes=None,missing=False,stale=False):
    a={'status':'OBSERVED','balance':(available+2)*UNIT,'reserve':UNIT,'selling_liabilities':UNIT,'available':available*UNIT}
    f={'status':'INSUFFICIENT_HISTORY','days':1,'required':8}
    if changes is not None:
        c=[x*UNIT for x in changes];o=sorted(c);m=o[len(o)//2];w=min(0,min(c))
        f={'status':'SCENARIO','days':len(c)+1,'daily_changes':c,'last_available':a['available'],'median_daily_change':m,'worst_daily_change':w,'base_7d':a['available']+7*m,'adverse_7d':a['available']+7*w}
    if missing:a={'status':'UNAVAILABLE'};f={'status':'UNAVAILABLE'}
    e={'network':'Stellar Testnet','checked_at':'2026-12-23T00:00:00+00:00','accounts':{'synthetic':a},'forecast':{'synthetic':f},'scope':'Synthetic fixture; no real portfolio.'}
    d=digest(e);p=analyst(e)
    return {'status':'STALE' if stale else 'FRESH','evidence':e,'digest':d,'analyst':p,'reviewer':independent_review(e,p,d),'execution':'DISABLED'}
def make():
    live=json.loads((ROOT/'COUNCIL_LIVE_CAPTURE.json').read_text())
    out=[{'id':'captured','title':'Captured Testnet treasury','source':'Observed Testnet 23 Dec; captured replay','frame':live}]
    for id,title,frame,want in [
        ('calm','Healthy treasury',synth(changes=[0]*7),'MONITOR'),
        ('current','Current reserve shortfall',synth(-1),'HUMAN_REVIEW'),
        ('projected','Adverse seven-day shortfall',synth(20,[-5]*7),'HUMAN_REVIEW'),
        ('outage','Missing wallet observation',synth(missing=True),'ABSTAIN'),
        ('cold','History still accumulating',synth(),'MONITOR'),
        ('stale','Stale observation',synth(stale=True),'BLOCKED_EVIDENCE'),
        ('tampered','Modified evidence',synth(),'BLOCKED_EVIDENCE')]:
        if id=='tampered':frame=copy.deepcopy(frame);frame['evidence']['accounts']['synthetic']['balance']+=UNIT
        out.append({'id':id,'title':title,'source':'Synthetic scenario','frame':frame,'expected_disposition':want})
    return out
if __name__=='__main__':print(json.dumps(make(),indent=2))
