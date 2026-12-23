"""Deterministic evidence-bound treasury agent. No money movement or signing."""
from decimal import Decimal
from hashlib import sha256
import json, datetime as dt, copy
from sentinel import amount, demo
UTC=dt.timezone.utc

def digest(value):
    return sha256(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()

def time(s):
    t=dt.datetime.fromisoformat(s.replace('Z','+00:00'))
    if t.tzinfo is None: raise ValueError('timezone required')
    return t.astimezone(UTC)

def nonnegative(x):
    if x=='0' or x=='0.0' or x=='0.0000000': return Decimal(0)
    return amount(x)

class SentinelAgent:
    def __init__(self, min_reserves=None,max_age_seconds=120):
        self.policy={k:amount(v) for k,v in (min_reserves or {}).items()}
        if not 1<=max_age_seconds<=3600: raise ValueError('invalid freshness bound')
        self.max_age=max_age_seconds
        self.last_ledger=-1
        self.highest_observed_ledger=-1
        self.last_source_digest=None
        self.incidents={}
        self.last_report=None
        self.last_now=None
        self.mode=None
    def review(self, evidence, *, now):
        now=time(now)
        if self.last_now and now<self.last_now: raise ValueError('clock regression')
        self.last_now=now
        problems=[]
        if evidence.get('mode') not in ('SYNTHETIC','STELLAR_TESTNET'): problems.append('unknown network mode')
        elif self.mode is None: self.mode=evidence['mode']
        elif evidence['mode']!=self.mode: problems.append('network mode mismatch')
        try:
            ledger=evidence['ledger']
            if type(ledger)!=int or ledger<0: raise ValueError()
            age=(now-time(evidence['observed_at'])).total_seconds()
            if age<0 or age>self.max_age: problems.append('stale or future observation')
            if ledger<self.highest_observed_ledger: problems.append('ledger regression')
            elif evidence.get('mode')==self.mode and 0<=age<=self.max_age:
                self.highest_observed_ledger=max(self.highest_observed_ledger,ledger)
            snapshot=digest({'ledger':ledger,'balances':evidence.get('balances'),'reconciliation':evidence.get('reconciliation')})
            if ledger==self.last_ledger and snapshot!=self.last_source_digest: problems.append('conflicting same-ledger evidence')
        except (ValueError,TypeError,KeyError,AttributeError): problems.append('invalid time or ledger')
        if evidence.get('complete') is not True: problems.append('incomplete source')
        rec=evidence.get('reconciliation',{})
        if rec.get('source_complete') is not True: problems.append('incomplete reconciliation')
        balances={}
        try:
            for k,v in evidence.get('balances',{}).items(): balances[k]=nonnegative(v)
        except (AttributeError,ValueError,TypeError): problems.append('invalid balances')
        if any(k not in balances for k in self.policy): problems.append('missing policy asset')
        # Never resolve an incident with a stale, incomplete or contradictory observation.
        found={}
        if not problems:
            self.last_ledger=ledger;self.last_source_digest=snapshot
            for k,required in self.policy.items():
                if balances[k]<required:
                    found['reserve:'+k]={'code':'RESERVE_BELOW_POLICY','asset':k,'observed':str(balances[k]),'threshold':str(required),'shortfall':str(required-balances[k]),'proposal':'REVIEW_RESERVE_POLICY'}
            for i in rec.get('invoices',[]):
                if i.get('status')=='REVIEW':
                    found['invoice:'+i['memo']]={'code':'INVOICE_EXCEPTION','invoice':i['memo'],'operation_ids':[e['operation_id'] for e in i.get('evidence',[])],'proposal':'REVIEW_INVOICE'}
            for a in rec.get('alerts',[]):
                if a.get('kind')=='unmatched_incoming':
                    found['payment:'+a['id']]={'code':'UNMATCHED_PAYMENT','operation_id':a['id'],'proposal':'VERIFY_PAYMENT_REFERENCE'}
        events=[]
        for key,prior in list(self.incidents.items()):
            if problems:
                state='SUSPENDED'
            elif key in found:
                state='RESUMED' if prior['state']=='SUSPENDED' else 'PERSISTENT'
            else: state='RESOLVED'
            event={'id':key,'state':state,**(found.pop(key) if key in found else prior['detail'])}
            events.append(event)
            if state=='RESOLVED': del self.incidents[key]
            else: self.incidents[key]={'state':state,'detail':{k:v for k,v in event.items() if k not in ('id','state')}}
        for key,detail in sorted(found.items()):
            self.incidents[key]={'state':'OPENED','detail':detail}
            events.append({'id':key,'state':'OPENED',**detail})
        action='ABSTAIN' if problems else 'INVESTIGATE' if self.incidents else 'WATCH'
        report={'mode':evidence.get('mode'),'decision':action,'at':now.isoformat(),'ledger':evidence.get('ledger'),'source_digest':digest(evidence),'previous_report_digest':digest(self.last_report) if self.last_report else None,'evidence_issues':problems,'events':events,'proposals':[{'incident_id':e['id'],'action':e['proposal'],'status':'HUMAN_REVIEW_REQUIRED','execution':'DISABLED'} for e in events if e['state'] in ('OPENED','RESUMED','PERSISTENT') and not problems],'execution':'DISABLED'}
        self.last_report=copy.deepcopy(report)
        return report

    def query(self,question):
        """Constrained intent routing. Every answer is derived from the latest report."""
        if self.last_report is None: return {'tool':'none','error':'No reviewed observation'}
        q=question.casefold();r=self.last_report
        if any(x in q for x in ('send','transfer','execute','sign','pay now','invia','trasferisci','esegui','firma','paga')):
            return {'tool':'refuse_execution','answer':'No execution capability. Only human review proposals are available.'}
        if any(x in q for x in ('evidence','source','why','perché','fonte','evidenza')):
            return {'tool':'evidence','source_digest':r['source_digest'],'issues':r['evidence_issues'],'ledger':r['ledger']}
        if any(x in q for x in ('proposal','action','proposta','azione')):
            return {'tool':'proposals','decision':r['decision'],'proposals':r['proposals']}
        if any(x in q for x in ('risk','incident','alert','risch','anomali')):
            return {'tool':'incidents','events':r['events']}
        return {'tool':'summary','decision':r['decision'],'open_incidents':len(self.incidents),'execution':r['execution']}

def scenario():
    """Designed scenario, deliberately synthetic: no actual treasury data."""
    rec=demo()
    clean={'source_complete':True,'invoices':[],'alerts':[]}
    base=dt.datetime(2026,12,23,12,0,tzinfo=UTC)
    agent=SentinelAgent({'USDC:DEMO_ISSUER':'2000'})
    reports=[]
    for step,(ledger,balance,complete,r) in enumerate([(100,'3000',True,clean),(101,'1400',True,rec),(102,'1400',True,rec),(103,'1500',False,rec),(102,'3000',True,clean),(104,'1400',True,rec),(105,'3000',True,clean)]):
        timestamp=(base+dt.timedelta(seconds=step*30)).isoformat()
        evidence={'mode':'SYNTHETIC','ledger':ledger,'observed_at':timestamp,'complete':complete,'balances':{'USDC:DEMO_ISSUER':balance},'reconciliation':r}
        reports.append(agent.review(evidence,now=timestamp))
    return {'mode':'SYNTHETIC AGENT REPLAY','policy':{'minimum_reserve':'2000 USDC:DEMO_ISSUER'},'reports':reports,'queries':[agent.query(q) for q in ['why?','show proposals','which risks remain?','send money']]}
if __name__=='__main__': print(json.dumps(scenario(),indent=2))
