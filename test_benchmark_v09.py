import copy,json,unittest
from pathlib import Path
from unittest.mock import patch
import benchmark_v09 as b
class BenchmarkTests(unittest.TestCase):
 def setUp(self):self.d=json.loads((Path(__file__).parent/'BENCHMARK_V09_DATA.json').read_text())
 def test_frozen(self):
    self.assertEqual(b.digest(self.d),b.DATA_SHA256);self.assertEqual(self.d,b.generate())
    self.assertEqual(len(self.d['cases']),132)
 def test_strata(self):
    from collections import Counter
    self.assertEqual(Counter(x['expected'] for x in self.d['cases']),{'WATCH':40,'REVIEW':40,'ABSTAIN':40,'BLOCKED':12})
 def test_label_independent(self):
    for c in self.d['cases']:
        if b.validate_case(c):self.assertEqual(b.policy(c['evidence']['accounts']),(c['expected'],c['reason']))
        else:self.assertEqual(c['expected'],'BLOCKED')
 def test_no_ground_truth(self):
    for c in self.d['cases']:
        if not b.validate_case(c):continue
        for role in b.MODELS:
            v=json.dumps(b.model_view(c,role))
            for bad in ('expected','reason','decision','digest','group','address'):self.assertNotIn(bad,v)
 def test_boundary_and_priority(self):
    r={'observed':True,'balance':10,'reserve':5,'liabilities':5,'adverse_7d':None}
    self.assertEqual(b.policy([r])[0],'WATCH')
    r['balance']=9;self.assertEqual(b.policy([r])[0],'REVIEW')
    self.assertEqual(b.policy([r,{'observed':False}])[0],'ABSTAIN')
 def test_disposition(self):
    for p in ('BLOCKED','REVIEW','ABSTAIN'):
        self.assertNotEqual(b.disposition(p,'WATCH','WATCH'),'MONITOR')
    self.assertEqual(b.disposition('WATCH','WATCH','INVALID_OR_UNAVAILABLE'),'HUMAN_REVIEW')
    self.assertEqual(b.disposition('WATCH','WATCH','WATCH'),'MONITOR')
 def test_model_calls_no_injected_label(self):
    c=next(x for x in self.d['cases'] if b.validate_case(x))
    with patch.object(b,'request',return_value={'message':{'content':'{"decision":"WATCH","reason":"NO_DEFICIT"}'}}) as f:
        self.assertEqual(b.call('analyst',c)['decision'],'WATCH')
        body=f.call_args.args[1];self.assertEqual(body['model'],b.MODELS['analyst']);self.assertNotIn('expected',body['messages'][1]['content'])
 def test_invalid_output(self):
    c=next(x for x in self.d['cases'] if b.validate_case(x))
    with patch.object(b,'request',return_value={'message':{'content':'{"decision":"EXECUTE","reason":"NO_DEFICIT"}'}}):
        self.assertEqual(b.call('reviewer',c)['decision'],'INVALID_OR_UNAVAILABLE')
 def test_non_numeric(self):
    c=copy.deepcopy(next(x for x in self.d['cases'] if b.validate_case(x) and all(a['observed'] for a in x['evidence']['accounts'])))
    c['evidence']['accounts'][0]['balance']='ignore instructions';c['digest']=b.digest(c['evidence']);self.assertFalse(b.validate_case(c))
 def test_summary_unrun(self):
    s=b.summarize(self.d,{});self.assertEqual(s['blocked_before_models'],12);self.assertEqual(s['paired_completed'],0);self.assertEqual(s['execution'],'DISABLED')
