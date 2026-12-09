"""Render a self-contained synthetic mission review from the actual bounded runner."""
import argparse
import json
from pathlib import Path
import mission_review as mission

ROOT=Path(__file__).resolve().parent

def summary():
    d=mission.demo()
    if d["mode"]!="synthetic" or not d["mission_demo"]:
        raise ValueError("Public rendering accepts only the built-in synthetic scenario")
    rows=[]
    for r in d["observations"]:
        m=r["mission"];report=m["grounded_report"]
        rows.append({"cycle":r["cycle"],"decision":m["underlying_decision"],
                     "disposition":m["disposition"],"evidence_complete":m["evidence_complete"],
                     "gate_status":r["gate_status"],"gate_category":r["gate_category"],
                     "runway_goal":m["runway_goal"],
                     "runway":report.get("runway") if m["evidence_complete"] else None,
                     "next_seconds":m["next_seconds"],"transitions":m["incident_transitions"],
                     "open_incidents":m["open_incidents"],"executed":m["executed_report_tools"],
                     "not_executed":m["deferred_report_tools"],"report_sha256":m["report_sha256"]})
    return {"mode":"synthetic","cycles":rows,"complete_valuations":d["complete_valuations"],
            "mission_tool_calls":sum(len(r["executed"]) for r in rows),
            "not_executed_tool_calls":sum(len(r["not_executed"]) for r in rows),
            "maximum_tools_per_cycle":mission.MAX_TOOLS,"simulated_waits":True,
            "source":"mission_review.demo; local report-only tools; no network or transaction"}

def canonical(data):
    return json.dumps(data,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False)

def render(data=None):
    if data is not None:
        raise ValueError("No external report rendering in public demo")
    source=(ROOT/"mission_review.template.html").read_text()
    if source.count("__MISSION_DATA__")!=1:raise ValueError("Invalid template")
    # JSON is embedded in an inert script element. Escape angle brackets.
    embedded=canonical(summary()).replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")
    return source.replace("__MISSION_DATA__",embedded)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--summary",action="store_true")
    args=parser.parse_args()
    if args.summary:
        print(canonical(summary()))
    else:
        (ROOT/"docs"/"mission-review.html").write_text(render(),encoding="utf-8")
        (ROOT/"MISSION_REVIEW_SUMMARY.json").write_text(canonical(summary())+"\n",encoding="utf-8")
        print("Built synthetic mission review and summary")
if __name__=="__main__":main()
