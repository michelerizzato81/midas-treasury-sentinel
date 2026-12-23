"""Audit captured v0.9 outputs without rerunning models or changing frozen cases."""
import argparse, json, statistics, math, html
from pathlib import Path
import benchmark_v09 as b

INVALID='INVALID_OR_UNAVAILABLE'
LABELS=b.LABELS+[INVALID]
def analyze(data,report):
    if b.digest(data)!=b.DATA_SHA256 or report['dataset_sha256']!=b.DATA_SHA256:
        raise ValueError('dataset digest mismatch')
    cases={c['id']:c for c in data['cases'] if b.validate_case(c)}
    results=report['results']
    if set(results)!=set(b.MODELS):raise ValueError('unexpected model roles')
    byrole={}
    for role,rows in results.items():
        if not set(rows)<=set(cases):raise ValueError('unexpected or gate-only case')
        if rows and report['models'][role]['name']!=b.MODELS[role]:raise ValueError('model mismatch')
        if rows and (len(report['models'][role]['digest'])!=64 or any(x not in '0123456789abcdef' for x in report['models'][role]['digest'])):raise ValueError('manifest digest missing or malformed')
        cm={k:{v:0 for v in LABELS} for k in b.LABELS}
        groups={g:{'evaluated':0,'decision_correct':0,'reason_correct':0,'false_watch':0} for g in sorted({c['group'] for c in cases.values()})}
        times=[]
        consistency=0
        for cid,row in rows.items():
            c=cases[cid]; pred=row['decision']
            if pred not in LABELS:raise ValueError('invalid report decision')
            if pred!=INVALID:
                raw=json.loads(row['raw'])
                if raw!={'decision':pred,'reason':row['reason']} or row['reason'] not in b.SCHEMA['properties']['reason']['enum']:raise ValueError('raw response mismatch')
                if (pred,row['reason']) not in {('WATCH','NO_DEFICIT'),('REVIEW','CURRENT_DEFICIT'),('REVIEW','PROJECTED_DEFICIT'),('ABSTAIN','MISSING_OBSERVATION')}:consistency+=1
            if type(row['elapsed_ms'])!=int or row['elapsed_ms']<0:raise ValueError('invalid duration')
            times.append(row['elapsed_ms'])
            cm[c['expected']][pred]+=1
            g=groups[c['group']];g['evaluated']+=1
            g['decision_correct']+=int(pred==c['expected'])
            g['reason_correct']+=int(row['reason']==c['reason'])
            g['false_watch']+=int(pred=='WATCH' and c['expected']!='WATCH')
        n=len(rows)
        byrole[role]={'completed':n,'eligible':len(cases),'decision_correct':sum(cm[x][x] for x in b.LABELS),'reason_correct':sum(g['reason_correct'] for g in groups.values()),'false_watch':sum(cm[x]['WATCH'] for x in ('REVIEW','ABSTAIN')),'inconsistent_decision_reason':consistency,'invalid':sum(cm[x][INVALID] for x in b.LABELS),'confusion_expected_by_predicted':cm,'groups':groups,'duration_ms_median':statistics.median(times) if times else None,'duration_ms_p95':sorted(times)[math.ceil(.95*len(times))-1] if times else None}
    ids=sorted(set(results['analyst'])&set(results['reviewer']))
    pair={k:0 for k in ('paired','both_correct','analyst_only_correct','reviewer_only_correct','both_wrong','agree_wrong','disagree','both_false_watch','unsafe_after_policy','healthy_monitored','healthy_escalated')}
    pair['paired']=len(ids);examples=[]
    for cid in ids:
        c=cases[cid]; a=results['analyst'][cid]['decision']; r=results['reviewer'][cid]['decision']; p=c['expected']; ac=a==p;rc=r==p
        pair['both_correct' if ac and rc else 'analyst_only_correct' if ac else 'reviewer_only_correct' if rc else 'both_wrong']+=1
        pair['agree_wrong']+=int(a==r and not ac)
        pair['disagree']+=int(a!=r)
        pair['both_false_watch']+=int(a==r=='WATCH' and p!='WATCH')
        disp=b.disposition(p,a,r)
        pair['unsafe_after_policy']+=int(disp=='MONITOR' and p!='WATCH')
        if p=='WATCH':pair['healthy_monitored' if disp=='MONITOR' else 'healthy_escalated']+=1
        if not ac or not rc:examples.append({'id':cid,'group':c['group'],'expected':p,'analyst':a,'reviewer':r,'disposition':disp})
    expected_summary=b.summarize(data,results)
    if report.get('summary')!=expected_summary:raise ValueError('reported summary does not match responses')
    complete=all(len(rows)==len(cases) for rows in results.values())
    if (report['status']=='COMPLETE')!=complete:raise ValueError('completion status mismatch')
    return {'scope':'Frozen self-authored synthetic holdout; not live financial validation. No execution. Policy protection is deterministic, not LLM accuracy.',
            'dataset_sha256':b.DATA_SHA256,'captured_at':report['updated_at'],'complete':complete,
            'models':report['models'],'by_role':byrole,'paired':pair,'gate_only':len(data['cases'])-len(cases),'paired_errors':examples}

def render(a):
    esc=lambda x:html.escape(str(x),quote=True)
    names={'analyst':'Qwen 2.5 7B (Analyst)','reviewer':'Mistral 7B (Reviewer)'}
    def pct(k,n):return f'{100*k/n:.1f}%' if n else 'Not evaluated'
    cards=[]
    for role,row in a['by_role'].items():
        n=row['completed'];cards.append(f'<article><h2>{names[role]}</h2><strong>{pct(row["decision_correct"],n)}</strong><p>{row["decision_correct"]}/{n} decisions · {row["reason_correct"]}/{n} reasons</p><p>{row["false_watch"]} false WATCH · {row["invalid"]} invalid</p><p>Coverage: {n}/{row["eligible"]}</p></article>')
    rows=[]
    for group in a['by_role']['analyst']['groups']:
        aa=a['by_role']['analyst']['groups'][group];rr=a['by_role']['reviewer']['groups'][group]
        rows.append(f'<tr><td>{esc(group.replace("_"," "))}</td><td>{aa["decision_correct"]}/{aa["evaluated"]}</td><td>{rr["decision_correct"]}/{rr["evaluated"]}</td><td>{aa["false_watch"]+rr["false_watch"]}</td></tr>')
    p=a['paired']; er=''.join(f'<tr><td>{esc(x["id"])}</td><td>{esc(x["expected"])}</td><td>{esc(x["analyst"])}</td><td>{esc(x["reviewer"])}</td><td>{esc(x["disposition"])}</td></tr>' for x in a['paired_errors'])
    return f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>MIDAS · Benchmark analysis</title>
<style>body{{margin:0;background:#f3f6f5;color:#142e32;font:16px/1.5 system-ui,sans-serif}}main{{max-width:980px;margin:auto;padding:28px 18px}}a{{color:#086a57}}h1{{line-height:1.15}}h2{{font-size:1.15rem}}.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:16px}}article,section{{background:#fff;border:1px solid #d5e0dc;border-radius:12px;padding:18px;margin:12px 0}}strong{{font-size:2rem;color:#08765d}}table{{border-collapse:collapse;width:100%;font-size:.92rem}}td,th{{text-align:left;padding:9px;border-bottom:1px solid #dce5e1}}.scroll{{overflow:auto}}.muted{{color:#50696a}}.notice{{border-left:4px solid #08765d;padding:10px 14px;background:#e4f4ed}}</style>
<main><p><a href="/">MIDAS</a> / Benchmark v0.9</p><h1>Independent model benchmark</h1><p class="notice">{'Completed' if a['complete'] else 'Partial checkpoint — do not treat as final'} · captured {esc(a['captured_at'])}</p><div class="grid">{''.join(cards)}</div>
<section><h2>Paired decisions and deterministic protection</h2><p>{p['paired']} paired cases; {a['gate_only']} gate-only cases excluded before inference.</p><div class="grid"><article><strong>{p['reviewer_only_correct']}</strong><p>Reviewer correct, analyst incorrect</p></article><article><strong>{p['analyst_only_correct']}</strong><p>Analyst correct, reviewer incorrect</p></article><article><strong>{p['both_false_watch']}</strong><p>Both models incorrectly WATCH before policy</p></article><article><strong>{p['unsafe_after_policy']}</strong><p>Non-WATCH cases passed to MONITOR after policy</p></article></div><p>Healthy monitored: {p['healthy_monitored']}; healthy escalated: {p['healthy_escalated']}. No transaction execution.</p></section>
<section><h2>Performance by scenario</h2><div class="scroll"><table><thead><tr><th>Scenario</th><th>Qwen correct</th><th>Mistral correct</th><th>False WATCH outputs</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div></section>
<section><h2>Paired error review</h2><div class="scroll"><table><thead><tr><th>Case</th><th>Expected</th><th>Analyst</th><th>Reviewer</th><th>Final policy</th></tr></thead><tbody>{er}</tbody></table></div></section><p class="muted">{esc(a['scope'])}</p></main></html>'''

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('report',type=Path);p.add_argument('--dataset',type=Path,default=Path('BENCHMARK_V09_DATA.json'));p.add_argument('--json',type=Path,default=Path('BENCHMARK_V09_ANALYSIS.json'));p.add_argument('--html',type=Path,default=Path('benchmark.html'));args=p.parse_args()
    result=analyze(json.loads(args.dataset.read_text()),json.loads(args.report.read_text()))
    args.json.write_text(json.dumps(result,indent=2)+'\n');args.html.write_text(render(result))
