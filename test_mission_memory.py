"""Persistent mission tests. Synthetic and injected transports only."""
from copy import deepcopy
from contextlib import closing,redirect_stdout,redirect_stderr
import io
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import patch
import guarded_trace as g
import mission_memory as m
import mission_review as mission
import portfolio as p

class Tests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/"mission.sqlite"
        self.c=p.demo_config()
        self.genesis=m.Journal.create(self.path,self.c,"synthetic")
    def open(self,**kw):
        return m.Journal(self.path,self.c,"synthetic",**kw)
    def append(self,j,slot=100,**kw):
        x=p.fixture(self.c,slot,**kw)
        now=max(x["observed_at"],j.not_before)
        x["observed_at"]=x["balance_at"]=now
        for q in x["prices"].values():q["at"]=now-10
        return j.record(x,now)
    def seed(self):
        with self.open() as j:
            j.begin(self.c,"synthetic")
            self.append(j)
            self.append(j,101,usdc="9000")
            return j.summary()
    def test_three_sessions(self):
        d=m.demo()
        self.assertEqual(d["final"]["entries"],7)
        self.assertEqual(d["final"]["sessions_with_entries"],3)
        self.assertTrue(d["sessions"][1]["early_restart_blocked"])
        self.assertEqual(d["timeline"][2]["core_decision"],"WATCH")
        self.assertEqual(d["timeline"][2]["disposition"],"OPERATOR_REVIEW")
        self.assertEqual(d["timeline"][4]["gate_category"],"slot_below_watermark")
        self.assertEqual(d["timeline"][5]["open_incidents"][0]["opened_cycle"],2)
        self.assertEqual(d["timeline"][6]["transitions"][0]["event"],"RESOLVED")
        self.assertEqual(d["final"]["open_incidents"],0)
        self.assertEqual(d,m.demo())
    def test_restore_exact_gate_and_incident_state(self):
        with self.open() as j:
            j.begin(self.c,"synthetic")
            self.append(j);self.append(j,101,usdc="9000")
            state=deepcopy(j.state);head=j.head;incidents=deepcopy(j.review.open)
        with self.open(expected_head=head) as j:
            self.assertEqual(j.state,state)
            self.assertEqual(j.review.open,incidents)
            self.assertEqual(j.review.cycle,2)
            j.begin(self.c,"synthetic")
            _,r,mr=self.append(j,102,usdc="9000")
            self.assertEqual(r["decision"],"WATCH")
            self.assertEqual(mr["disposition"],"OPERATOR_REVIEW")
    def test_exact_replay_after_restart(self):
        with self.open() as j:
            j.begin(self.c,"synthetic")
            x=p.fixture(self.c)
            j.record(x,1000);head=j.head
        with self.open(expected_head=head) as j:
            j.begin(self.c,"synthetic")
            state,report,mr=j.record(x,j.not_before)
            self.assertEqual(report["decision"],"BACKOFF")
            self.assertEqual(state["watermark"]["slot"],100)
            self.assertEqual(mr["disposition"],"NEEDS_EVIDENCE")
    def test_partial_watermark_survives(self):
        self.seed()
        with self.open() as j:
            j.begin(self.c,"synthetic")
            x=p.fixture(self.c,103,usdc="9000")
            at=j.not_before;x["observed_at"]=x["balance_at"]=at
            for q in x["prices"].values():q["at"]=at-10
            x["prices"][p.USDC]=None
            j.record(x,at)
        with self.open() as j:
            calls=[]
            def src(minimum):
                calls.append(minimum)
                x=p.fixture(self.c,102);x["observed_at"]=x["balance_at"]=j.not_before
                for q in x["prices"].values():q["at"]=j.not_before-10
                return x,False
            r=g.run_cycles(self.c,src,1,mode="synthetic",clock=lambda:j.not_before,memory=j)
            self.assertEqual(calls,[103])
            self.assertEqual(r["observations"][0]["gate_category"],"slot_below_watermark")
            self.assertEqual(j.state["agent"]["last_good"]["slot"],101)
    def test_early_restart_zero_calls(self):
        d=self.seed()
        with self.open() as j:
            calls=[]
            r=g.run_cycles(self.c,lambda s:calls.append(s),1,mode="synthetic",clock=lambda:j.not_before-1,memory=j)
            self.assertEqual(calls,[])
            self.assertEqual(r["stop_reason"],"persistent_backoff_or_capacity")
            self.assertEqual(j.summary(),d)
    def test_unavailable_records_suspend(self):
        self.seed()
        with self.open() as j:
            j.begin(self.c,"synthetic")
            _,r,mr=j.record(None,j.not_before)
            self.assertEqual(r["decision"],"BACKOFF")
            self.assertEqual(mr["open_incidents"][0]["status"],"unknown")
        with self.open() as j:
            self.assertTrue(j.review.evidence_gap)
            self.assertEqual(j.review.cycle,3)
    def test_provider_stop_disallows_second_record(self):
        with self.open() as j:
            j.begin(self.c,"synthetic")
            j.record(None,1000,provider_stop=True)
            self.assertFalse(j.ready(j.not_before))
            with self.assertRaises(ValueError):j.record(None,j.not_before)
        with self.open() as j:
            j.begin(self.c,"synthetic")
            self.assertFalse(j.ready(j.not_before-1))
            self.assertTrue(j.ready(j.not_before))
    def test_bound_once(self):
        with self.open() as j:
            j.begin(self.c,"synthetic")
            with self.assertRaises(ValueError):j.begin(self.c,"synthetic")
    def test_scope_and_mode_mismatch(self):
        changed=deepcopy(self.c);changed["minimum_runway_months"]="7"
        with self.assertRaises(ValueError):
            with m.Journal(self.path,changed,"synthetic"):pass
        with self.assertRaises(ValueError):
            with m.Journal(self.path,self.c,"live"):pass
    def test_independent_head_mismatch(self):
        self.seed()
        with self.assertRaises(ValueError):
            with self.open(expected_head=self.genesis):pass
    def test_tail_truncation_detected_with_retained_head(self):
        d=self.seed()
        with closing(sqlite3.connect(self.path)) as con, con:con.execute("DELETE FROM journal WHERE seq=2")
        with self.assertRaises(ValueError):
            with self.open(expected_head=d["head_sha256"]):pass
        with self.open() as j:self.assertEqual(j.count,1) # no external anchor
    def test_tampered_result(self):
        self.seed()
        with closing(sqlite3.connect(self.path)) as con, con:con.execute("UPDATE journal SET result='{}' WHERE seq=1")
        with self.assertRaises(ValueError):
            with self.open():pass
    def test_tampered_state_hash(self):
        self.seed()
        with closing(sqlite3.connect(self.path)) as con, con:con.execute("UPDATE journal SET state_sha256='wrong' WHERE seq=1")
        with self.assertRaises(ValueError):
            with self.open():pass
    def test_missing_middle_row(self):
        self.seed()
        with self.open() as j:
            j.begin(self.c,"synthetic");self.append(j,102)
        with closing(sqlite3.connect(self.path)) as con, con:con.execute("DELETE FROM journal WHERE seq=2")
        with self.assertRaises(ValueError):
            with self.open():pass
    def test_concurrent_session_rejected(self):
        with self.open() as j:
            code="import mission_memory as m,portfolio as p,sys;\nwith m.Journal(sys.argv[1],p.demo_config(),'synthetic'): pass"
            r=subprocess.run([sys.executable,"-c",code,str(self.path)],capture_output=True,timeout=8)
            self.assertNotEqual(r.returncode,0)
            self.assertIn(b"BlockingIOError",r.stderr)
    def test_crash_after_committed_record(self):
        code="""import os,sys,mission_memory as m,portfolio as p
c=p.demo_config()
with m.Journal(sys.argv[1],c,"synthetic") as j:
 j.begin(c,"synthetic")
 j.record(p.fixture(c),1000)
 os._exit(23)
"""
        r=subprocess.run([sys.executable,"-c",code,str(self.path)],capture_output=True,timeout=8)
        self.assertEqual(r.returncode,23)
        with self.open() as j:
            self.assertEqual(j.count,1)
            self.assertEqual(j.state["watermark"]["slot"],100)
            self.assertEqual(j.review.cycle,1)
    def test_atomic_failed_insert(self):
        with self.open() as j:
            j.begin(self.c,"synthetic")
            self.append(j)
            before=j.summary()
            # Artificial disk/write failure via a local test-only trigger.
            j.con.execute("CREATE TRIGGER reject_insert BEFORE INSERT ON journal BEGIN SELECT RAISE(ABORT,'injected'); END")
            with self.assertRaises(sqlite3.IntegrityError):self.append(j,101)
            self.assertEqual(j.summary(),before)
            self.assertEqual(j.review.cycle,1)
            j.con.execute("DROP TRIGGER reject_insert")
        with self.open(expected_head=before["head_sha256"]) as j:self.assertEqual(j.count,1)
    def test_journal_error_no_retry(self):
        with self.open() as j:
            calls=[]
            def src(minimum):calls.append(minimum);return p.fixture(self.c),False
            with patch.object(j,"record",side_effect=OSError("injected write failure")):
                with self.assertRaises(OSError):
                    g.run_cycles(self.c,src,2,mode="synthetic",clock=lambda:1000,wait=lambda _:None,memory=j)
            self.assertEqual(calls,[None])
            self.assertEqual(j.count,0)
    def test_capacity_stops_before_source(self):
        self.seed()
        with patch.object(m,"MAX_ENTRIES",2):
            with self.open() as j:
                r=g.run_cycles(self.c,lambda _:self.fail("Source called"),1,mode="synthetic",clock=lambda:j.not_before,memory=j)
                self.assertEqual(r["cycles_completed"],0)
                self.assertEqual(r["stop_reason"],"persistent_backoff_or_capacity")
    def test_session_limit(self):
        with self.open() as j:
            j.begin(self.c,"synthetic")
            for _ in range(8):j.record(None,max(1000,j.not_before))
            self.assertFalse(j.ready(j.not_before))
    def test_private_and_existing_only(self):
        self.assertEqual(self.path.stat().st_mode&0o777,0o600)
        with self.assertRaises(FileExistsError):m.Journal.create(self.path,self.c,"synthetic")
        with self.assertRaises(FileNotFoundError):
            with m.Journal(self.path.with_name("absent.sqlite"),self.c,"synthetic"):pass
        self.path.chmod(0o644)
        with self.assertRaises(ValueError):
            with self.open():pass
    def test_symlink_rejected(self):
        link=self.path.with_name("link.sqlite");link.symlink_to(self.path)
        with self.assertRaises(OSError):
            with m.Journal(link,self.c,"synthetic"):pass
    def test_malformed_event_no_commit(self):
        with self.open() as j:
            j.begin(self.c,"synthetic")
            with self.assertRaises(ValueError):j.record({"number":float("nan")},1000)
            self.assertEqual(j.count,0)
    def test_no_mixed_modes_from_gate(self):
        with self.open() as j:
            j.begin(self.c,"synthetic")
            x=p.fixture(self.c);x["mode"]="live"
            _,r,_=j.record(x,1000)
            self.assertEqual(r["gate"]["category"],"mode_mismatch")
            self.assertIsNone(j.state["watermark"])
    def test_code_identity_mismatch(self):
        with patch.object(m,"code_identity",return_value={"changed":"version"}):
            with self.assertRaises(ValueError):
                with self.open():pass
    def test_clock_regression_during_acquisition(self):
        with self.open() as j:
            wall=[1000]
            def source(_):wall[0]=999;return p.fixture(self.c),False
            r=g.run_cycles(self.c,source,1,mode="synthetic",clock=lambda:wall[0],memory=j)
            self.assertEqual(r["stop_reason"],"receipt_clock_regressed")
            self.assertEqual(j.count,0)
    def test_cutoff_and_live_cycle_limit(self):
        path=self.path.with_name("live.sqlite");m.Journal.create(path,self.c,"live")
        with m.Journal(path,self.c,"live") as j:
            with self.assertRaises(ValueError):
                g.run_cycles(self.c,lambda _:self.fail("Source called"),4,mode="live",memory=j)
            r=g.run_cycles(self.c,lambda _:self.fail("Source called"),1,mode="live",clock=lambda:g.CUTOFF,memory=j)
            self.assertEqual(r["stop_reason"],"local_cutoff_or_clock")
            self.assertEqual(j.count,0)
    def test_live_cli_injected_resume(self):
        config=m.live_config()
        path=self.path.with_name("live.sqlite");head=m.Journal.create(path,config,"live")
        class Fake:
            def __init__(self,*a,**kw):pass
            def request(self,_):return {"status":{"mode":"live","counts":{"treasury-sentinel":{}},"paused_until":0}}
        run=g.run_cycles
        for i in range(2):
            output=Path(self.temp.name)/("report-"+str(i)+".json")
            now=1000+i*120
            calls=[]
            def injected(c,client):
                def source(minimum):
                    calls.append(minimum)
                    x=p.fixture(c,100+i);x["mode"]="live";x["observed_at"]=x["balance_at"]=now
                    for q in x["prices"].values():q["at"]=now-10
                    return x,False
                return source
            def bounded(*a,**kw):return run(*a,**kw,clock=lambda:now)
            argv=["guarded_trace.py","--live","--mission","--gateway-socket","/fake","--cycles","1","--output",str(output),"--memory",str(path),"--expected-head",head]
            out=io.StringIO();err=io.StringIO()
            with patch("sys.argv",argv),patch.dict("sys.modules",{"client":types.SimpleNamespace(Client=Fake)}),patch.object(g,"guarded_source",injected),patch.object(g,"run_cycles",bounded),redirect_stdout(out),redirect_stderr(err):
                self.assertEqual(g.main(),0)
            self.assertEqual(calls,[None if i==0 else 100])
            self.assertEqual(err.getvalue(),"")
            d=json.loads(out.getvalue());head=d["persistent_memory"]["head_sha256"]
            self.assertEqual(d["persistent_memory"]["entries"],i+1)
            self.assertNotIn("grounded_report",out.getvalue())
            self.assertEqual(output.stat().st_mode&0o777,0o600)
        with m.Journal(path,config,"live",expected_head=head) as j:self.assertEqual(j.last_session,2)

if __name__=="__main__":unittest.main()
