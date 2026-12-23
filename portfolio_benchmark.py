"""Reproducible synthetic walk-forward forecast benchmark, no trained weights."""
import datetime as dt,json,random,statistics
from pathlib import Path
from portfolio import forecast,UNIT
def benchmark():
    result=[]
    for name in ('steady_drain','noisy_drain','regime_reversal','flat'):
        rng=random.Random(77);values=[10000*UNIT]
        for i in range(1,91):
            step={'steady_drain':-30,'noisy_drain':-30+rng.randint(-100,100),'regime_reversal':-50 if i<45 else 50,'flat':0}[name]
            values.append(values[-1]+step*UNIT)
        errors=[];naive=[];adverse=[]
        for i in range(7,len(values)-7):
            hist=[((dt.datetime(2026,1,1,tzinfo=dt.timezone.utc)+dt.timedelta(days=j)).isoformat(),values[j]) for j in range(max(0,i-30),i+1)]
            pred=forecast(hist);actual=values[i+7]
            errors.append(abs(pred['base_7d']-actual)/UNIT);naive.append(abs(values[i]-actual)/UNIT)
            adverse.append(actual<pred['adverse_7d'])
        result.append({'scenario':name,'origins':len(errors),'model_mae_xlm':round(statistics.mean(errors),2),'naive_mae_xlm':round(statistics.mean(naive),2),'adverse_scenario_exceeded_count':sum(adverse)})
    return {'scope':'Synthetic walk-forward overlapping seven-day targets; no live validation, no probability claim. Naive baseline keeps current liquidity unchanged.','scenarios':result}
if __name__=='__main__':print(json.dumps(benchmark(),indent=2))
