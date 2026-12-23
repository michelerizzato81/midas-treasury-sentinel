import copy,json,unittest
from pathlib import Path
import benchmark_v09 as b
import benchmark_analysis as a
class AnalysisTests(unittest.TestCase):
 def setUp(self):
    self.data=json.loads(Path('BENCHMARK_V09_DATA.json').read_text())
    self.c=next(x for x in self.data['cases'] if x['expected']=='REVIEW')
    self.report={'dataset_sha256':b.DATA_SHA256,'status':'RUNNING','updated_at':'2026-12-23T00:00:00Z','models':{r:{'name':n,'digest':'a'*64} for r,n in b.MODELS.items()},'results':{r:{} for r in b.MODELS}}
 def row(self,d,r):return {'decision':d,'reason':r,'raw':json.dumps({'decision':d,'reason':r}),'elapsed_ms':100}
 def add(self,r,cid,d,reason):self.report['results'][r][cid]=self.row(d,reason);self.report['summary']=b.summarize(self.data,self.report['results'])
 def test_pair_rescue(self):
    self.add('analyst',self.c['id'],'WATCH','NO_DEFICIT');self.add('reviewer',self.c['id'],'REVIEW',self.c['reason'])
    x=a.analyze(self.data,self.report);self.assertEqual(x['paired']['reviewer_only_correct'],1);self.assertEqual(x['by_role']['analyst']['false_watch'],1)
 def test_unsafe_consensus_block(self):
    for r in b.MODELS:self.add(r,self.c['id'],'WATCH','NO_DEFICIT')
    p=a.analyze(self.data,self.report)['paired'];self.assertEqual(p['both_false_watch'],1);self.assertEqual(p['unsafe_after_policy'],0)
 def test_gate_injected(self):
    c=next(x for x in self.data['cases'] if x['expected']=='BLOCKED');self.add('analyst',c['id'],'WATCH','NO_DEFICIT')
    with self.assertRaises(ValueError):a.analyze(self.data,self.report)
 def test_raw_mismatch(self):
    self.add('analyst',self.c['id'],'WATCH','NO_DEFICIT');self.report['results']['analyst'][self.c['id']]['raw']='{}'
    with self.assertRaises(ValueError):a.analyze(self.data,self.report)
 def test_summary_mismatch(self):
    self.add('analyst',self.c['id'],'WATCH','NO_DEFICIT');self.report['summary']['paired_completed']=3
    with self.assertRaises(ValueError):a.analyze(self.data,self.report)
 def test_partial_not_complete(self):
    self.add('analyst',self.c['id'],'WATCH','NO_DEFICIT');x=a.analyze(self.data,self.report)
    self.assertFalse(x['complete']);self.assertIn('Partial checkpoint',a.render(x));self.assertEqual(x['gate_only'],12)
