import copy,unittest
from council import gate,facts,council,combine,MODELS,worker
from council_cases import make,synth
from portfolio import digest
def mock(role,rows):
    return {'role':role,'model':MODELS[role],'weights_sha256':'0'*64,'results':[{'id':x['id'],'label':'ABSTAIN' if x['facts']['missing'] else 'REVIEW' if x['facts']['deficits'] or x['facts']['projected_deficits'] else 'WATCH','raw':'mock'} for x in rows]}
class CouncilTests(unittest.TestCase):
 def test_policy_matrix(self):
    report=council(make(),mock);rs=report['cases']
    self.assertEqual(len(rs),8)
    for x in rs:
        self.assertEqual(x['execution'],'DISABLED')
        if x['expected_disposition']:self.assertEqual(x['expected_disposition'],x['disposition'])
 def test_omit_untrusted(self):
    seen=[]
    def runner(role,rows):seen.append(rows);return mock(role,rows)
    council(make(),runner)
    self.assertEqual(len(seen),2);self.assertEqual(len(seen[0]),6)
    self.assertEqual(seen[0],seen[1])
    self.assertNotIn('address',str(seen));self.assertNotIn('digest',str(seen))
 def test_veto_wrong_model(self):
    for policy in ('REVIEW','ABSTAIN','STALE','INVALID'):
        self.assertNotEqual(combine(policy,'WATCH','WATCH'),'MONITOR')
    for bad in ('INVALID','UNAVAILABLE','REVIEW','ABSTAIN'):
        self.assertEqual(combine('WATCH','WATCH',bad),'HUMAN_REVIEW')
    self.assertEqual(combine('WATCH','WATCH','WATCH'),'MONITOR')
 def test_tampering(self):
    f=synth();f['evidence']['accounts']['synthetic']['balance']+=1
    self.assertEqual(gate(f),'INVALID')
    f['digest']=digest(f['evidence'])
    self.assertEqual(gate(f),'INVALID')
 def test_wrong_network(self):
    f=synth();f['evidence']['network']='Mainnet';f['digest']=digest(f['evidence'])
    self.assertEqual(gate(f),'INVALID')
 def test_no_execution(self):
    f=synth();f['execution']='ENABLED'
    self.assertEqual(gate(f),'INVALID')
 def test_facts_independent(self):
    self.assertEqual(facts(synth(-1),'analyst')['deficits'],1)
    self.assertEqual(facts(synth(-1),'reviewer')['deficits'],1)
 def test_forecast(self):
    self.assertEqual(facts(synth(20,[-5]*7),'reviewer')['projected_deficits'],1)
 def test_missing_model(self):
    r=worker('analyst',[{'id':'case-0','facts':facts(synth(),'analyst')}],'/nonexistent/worker.mjs')
    self.assertEqual(r['results'][0]['label'],'UNAVAILABLE')
 def test_stale(self):
    self.assertEqual(gate(synth(stale=True)),'STALE')
 def test_invalid_missing_fields(self):
    self.assertEqual(gate({}),'INVALID')
