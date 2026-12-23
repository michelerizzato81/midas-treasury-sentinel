"""Experimental second opinion: model can only corroborate the trained classifier."""
import json,subprocess
from pathlib import Path
from learned_router import route
ROOT=Path(__file__).resolve().parent
def local_qwen(question):
    result=subprocess.run(['node',str(ROOT/'llm'/'qwen_router.mjs'),question[:500]],capture_output=True,text=True,timeout=90,check=True)
    data=json.loads(result.stdout)
    rows=data['results']
    if len(rows)!=1:raise ValueError('unexpected model response')
    return rows[0]['route']
def review(agent,question,model,adviser=local_qwen):
    # All actual report content comes from the existing deterministic agent.
    baseline=route(agent,question,model)
    if baseline['tool'] in ('refuse_execution','none','clarify'):
        return {**baseline,'llm_review':'not_invoked'}
    try:
        label=adviser(question)
        state='agrees' if label==baseline['tool'] else 'disagrees_or_abstains'
    except Exception:state='unavailable'
    return {**baseline,'llm_review':state}
