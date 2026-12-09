"""Regression tests for the goal-driven mission layer; all observations injected."""
from copy import deepcopy
from contextlib import redirect_stdout, redirect_stderr
import io
import json
import os
from pathlib import Path
import tempfile
import types
import unittest
from unittest.mock import patch
import ask
import evidence_gate as gate
import guarded_trace as g
import mission_review as m
import portfolio as p

class MissionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result=m.demo()
        cls.rows=[x["mission"] for x in cls.result["observations"]]
    def test_eight_cycle_replay(self):
        self.assertEqual(self.result["cycles_completed"],8)
        self.assertEqual(self.result["complete_valuations"],6)
        self.assertEqual([x["underlying_decision"] for x in self.rows],
                         ["BASELINE","INVESTIGATE","WATCH","BACKOFF","BACKOFF","INVESTIGATE","INVESTIGATE","INVESTIGATE"])
        self.assertEqual([x["disposition"] for x in self.rows],
                         ["MONITOR","OPERATOR_REVIEW","OPERATOR_REVIEW","NEEDS_EVIDENCE","NEEDS_EVIDENCE","OPERATOR_REVIEW","OPERATOR_REVIEW","OPERATOR_REVIEW"])
    def test_persistent_watch(self):
        x=self.rows[2]
        self.assertEqual(x["runway_goal"],"below_policy")
        self.assertEqual(x["open_incidents"][0]["opened_cycle"],2)
        self.assertEqual(x["open_incidents"][0]["last_confirmed_cycle"],3)
        self.assertEqual(x["incident_transitions"][0]["event"],"CONTINUED")
        self.assertIn("runway",[t["tool"] for t in x["executed_report_tools"]])
    def test_outage_and_regression_suspend_not_close(self):
        for x in self.rows[3:5]:
            self.assertTrue(x["source_gap_open"])
            self.assertFalse(x["evidence_complete"])
            self.assertEqual(x["runway_goal"],"unknown")
            self.assertEqual(x["open_incidents"][0]["status"],"unknown")
            self.assertIsNone(x["open_incidents"][0]["current_alert_pointer"])
            self.assertEqual(x["open_incidents"][0]["last_confirmed_cycle"],3)
            self.assertNotIn("RESOLVED",[a["event"] for a in x["incident_transitions"]])
            self.assertEqual({a["tool"] for a in x["executed_report_tools"]},{"summary","evidence","alerts"})
        self.assertEqual(self.result["observations"][4]["gate_category"],"slot_below_watermark")
    def test_recovery_does_not_close_breach(self):
        x=self.rows[5]
        self.assertFalse(x["source_gap_open"])
        self.assertEqual(x["runway_goal"],"below_policy")
        self.assertEqual(x["open_incidents"][0]["opened_cycle"],2)
        self.assertEqual([a["event"] for a in x["incident_transitions"]],["EVIDENCE_RECOVERED","RESUMED"])
    def test_restriction_then_closure(self):
        self.assertEqual({a["kind"] for a in self.rows[6]["open_incidents"]},
                         {"runway_account_restricted","runway_below_policy"})
        x=self.rows[7]
        self.assertEqual(x["runway_goal"],"observed_within_policy")
        self.assertEqual(x["open_incidents"],[])
        self.assertEqual({a["kind"] for a in x["incident_transitions"] if a["event"]=="RESOLVED"},
                         {"runway_account_restricted","runway_below_policy"})
        self.assertIn("runway",[a["tool"] for a in x["executed_report_tools"]])
        self.assertTrue(any("verify_resolution_operating_runway"==r["reason"] for t in x["executed_report_tools"] for r in t["reasons"]))
    def test_hash_and_tool_reproduction(self):
        for row in self.rows:
            report=row["grounded_report"]
            self.assertEqual(row["report_sha256"],m.digest(report))
            for t in row["executed_report_tools"]:
                self.assertEqual(t["result"],ask.execute(report,t["tool"],t["account"]))
                self.assertEqual(t["result_sha256"],m.digest(t["result"]))
            for t in row["executed_report_tools"]+row["deferred_report_tools"]:
                for reason in t["reasons"]:
                    value=report
                    for part in reason["report_pointer"].split("/")[1:]:
                        value=value[int(part)] if isinstance(value,list) else value[part]
    def test_budget_and_deferred(self):
        total=0
        for row in self.rows:
            executed=row["executed_report_tools"]
            queued=executed+row["deferred_report_tools"]
            self.assertLessEqual(len(executed),m.MAX_TOOLS)
            self.assertEqual(len(queued),len({(a["tool"],a["account"]) for a in queued}))
            self.assertEqual([x["priority"] for x in queued],sorted(x["priority"] for x in queued))
            self.assertEqual([x["tool"] for x in executed[:2]],["summary","evidence"])
            total+=len(executed)
        self.assertEqual(total,32)
        self.assertGreater(len(self.rows[1]["deferred_report_tools"]),0)
    def test_not_configured_not_healthy(self):
        c=p.demo_config();c["monthly_expense_usd"]=None
        x=p.fixture(c)
        _,r=gate.advance(gate.initial(c),c,x,received_at=x["observed_at"])
        self.assertEqual(m.Mission().review(r)["runway_goal"],"not_configured")
    def test_resolved_without_new_event_still_reviewed(self):
        mission=m.Mission()
        r=deepcopy(self.rows[2]["grounded_report"])
        mission.review(r)
        r=deepcopy(self.rows[0]["grounded_report"])
        r.update(decision="WATCH",new_events=[])
        result=mission.review(r)
        self.assertEqual(result["disposition"],"OPERATOR_REVIEW")
        self.assertEqual(result["incident_transitions"][0]["event"],"RESOLVED")
    def test_review_repeatable(self):
        self.assertEqual(self.result,m.demo())

class IntegrationTests(unittest.TestCase):
    def run_injected(self,review=None,stop=False,mode="live"):
        c=p.demo_config()
        c["policy"].update(normal_seconds=60,rapid_seconds=30,max_backoff_seconds=120)
        vals=[p.fixture(c),p.fixture(c,101,usdc="9000"),p.fixture(c,102,usdc="9000")]
        for v in vals:v["mode"]=mode
        calls=[];waits=[];wall=[1000];elapsed=[0]
        def source(minimum):
            i=len(calls);calls.append(minimum)
            x=vals[i];wall[0]=x["observed_at"]
            return x,stop and i==1
        def wait(n):
            waits.append(n);elapsed[0]+=n
        r=g.run_cycles(c,source,3,mode=mode,clock=lambda:wall[0],
                       wait=wait,monotonic=lambda:elapsed[0],review=review)
        return r,calls,waits
    def test_no_extra_source_calls_or_changed_cadence(self):
        before,calls,waits=self.run_injected()
        after,ac,aw=self.run_injected(m.Mission().review)
        self.assertEqual(calls,ac);self.assertEqual(waits,aw)
        for row in after["observations"]:row.pop("mission")
        self.assertEqual(before,after)
    def test_stop_after_provider_failure(self):
        r,calls,waits=self.run_injected(m.Mission().review,stop=True)
        self.assertEqual(len(calls),2)
        self.assertEqual(r["stop_reason"],"gateway_failure_no_retry")
        self.assertEqual(len(r["observations"]),2)
    def test_review_copy_cannot_change_schedule(self):
        def mutate(r):
            r["next_seconds"]=1;r["decision"]="changed"
            return {"local":True}
        original,calls,waits=self.run_injected()
        result,ac,aw=self.run_injected(mutate)
        self.assertEqual(calls,ac);self.assertEqual(waits,aw)
        for row in result["observations"]:row.pop("mission")
        self.assertEqual(original,result)
    def test_cutoff_and_cycle_limit_preserved(self):
        c=p.demo_config()
        with self.assertRaises(ValueError):
            g.run_cycles(c,lambda _:self.fail("Source called"),4,mode="live",review=m.Mission().review)
        r=g.run_cycles(c,lambda _:self.fail("Source called"),1,mode="live",
                       clock=lambda:g.CUTOFF,review=m.Mission().review)
        self.assertEqual(r["cycles_completed"],0)
    def test_callback_failure_stops_before_next_source(self):
        c=p.demo_config();calls=[]
        def source(minimum):
            calls.append(minimum);return p.fixture(c),False
        def fail(_):raise RuntimeError("local review failed")
        with self.assertRaises(RuntimeError):
            g.run_cycles(c,source,2,mode="synthetic",clock=lambda:1000,wait=lambda _:None,review=fail)
        self.assertEqual(calls,[None])
    def test_private_output_preflight(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"report.json"
            g.private_mission_path(path)
            path.touch()
            with self.assertRaises(ValueError):g.private_mission_path(path)
            Path(temp).chmod(0o755)
            with self.assertRaises(ValueError):g.private_mission_path(Path(temp)/"new.json")
    def test_cli_invalid_output_before_gateway(self):
        with patch("sys.argv",["guarded_trace.py","--live","--mission","--gateway-socket","/fake"]):
            with patch.object(g,"live_time",side_effect=AssertionError("clock should not be reached")):
                with self.assertRaises(ValueError):g.main()
    def test_live_cli_private_report_injected_no_values_on_stdout(self):
        class Fake:
            def __init__(self,*a,**kw):pass
            def request(self,_):return {"status":{"mode":"live","counts":{"treasury-sentinel":{}},"paused_until":0}}
        def injected(c,client):
            v=p.fixture(c);v["mode"]="live"
            return lambda minimum:(v,False)
        with tempfile.TemporaryDirectory() as temp:
            output=Path(temp)/"report.json"
            argv=["guarded_trace.py","--live","--mission","--gateway-socket","/fake","--cycles","1","--output",str(output)]
            stdout=io.StringIO();stderr=io.StringIO()
            # run_cycles defaults bind their clock at function definition; inject a clock explicitly.
            run=g.run_cycles
            def bounded(*a,**kw):return run(*a,**kw,clock=lambda:1000)
            with patch("sys.argv",argv),patch.dict("sys.modules",{"client":types.SimpleNamespace(Client=Fake)}),patch.object(g,"guarded_source",injected),patch.object(g,"run_cycles",bounded),redirect_stdout(stdout),redirect_stderr(stderr):
                self.assertEqual(g.main(),0)
            self.assertEqual(stderr.getvalue(),"")
            result=json.loads(stdout.getvalue())
            self.assertEqual(set(result),{"mode","cycles_completed","complete_valuations","stop_reason","private_mission_report_written"})
            self.assertTrue(result["private_mission_report_written"])
            self.assertEqual(output.stat().st_mode&0o777,0o600)
            report=json.loads(output.read_text())
            self.assertIn("grounded_report",report["observations"][0]["mission"])

if __name__=="__main__":unittest.main()
