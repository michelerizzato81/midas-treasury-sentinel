"""Reproducible, synthetic treasury stress model; no prices, trades, or recommendations."""
import math, random, json
from dataclasses import dataclass,asdict
@dataclass(frozen=True)
class Scenario:
    name:str
    daily_vol:float
    drift:float
    stable_floor:float
    daily_net_outflow:float
    outflow_vol:float
    haircut:float
    liquidation_fraction:float

SCENARIOS=(
    Scenario('Baseline',.035,0,.995,350,120,.05,.80),
    Scenario('Market shock',.09,-.015,.98,500,200,.20,.55),
    Scenario('Combined liquidity stress',.12,-.025,.85,800,350,.35,.30),
)
INITIAL_STABLE_USD=20_000
INITIAL_VOLATILE_USD=30_000
TARGET_RESERVE_USD=10_000

def quantile(values,p):
    if not values or not 0<=p<=1:raise ValueError('invalid quantile')
    a=sorted(values);i=(len(a)-1)*p;lo=math.floor(i);hi=math.ceil(i)
    return a[lo]+(a[hi]-a[lo])*(i-lo)

def simulate(s,paths=10000,days=30,seed=20261223):
    if type(paths)!=int or not 1<=paths<=100000 or type(days)!=int or not 1<=days<=365:raise ValueError('invalid simulation size')
    if not (0<s.stable_floor<=1 and 0<=s.haircut<=1 and 0<=s.liquidation_fraction<=1 and s.daily_vol>=0 and s.outflow_vol>=0):raise ValueError('invalid assumptions')
    rng=random.Random(seed)
    losses=[];terminal_liquidity=[];gaps=[];breach=0;reserve=0
    day_buckets=[[] for _ in range(days)]
    for _ in range(paths):
        volatile=INITIAL_VOLATILE_USD;stable=INITIAL_STABLE_USD;spent=0;max_gap=0;any_breach=False;any_reserve=False
        for day in range(days):
            shock=rng.gauss(0,1); independent=rng.gauss(0,1)
            volatile*=math.exp(s.drift-.5*s.daily_vol**2+s.daily_vol*shock)
            # Fixed stablecoin depeg assumption; outflow stress partially correlated with price falls.
            stable=INITIAL_STABLE_USD*(1-(1-s.stable_floor)*(day+1)/days)
            spent+=max(0,s.daily_net_outflow+s.outflow_vol*(-.5*shock+math.sqrt(.75)*independent))
            # Hypothetical monetizable fraction of inventory, not actual liquidation.
            liquidity=stable+volatile*s.liquidation_fraction*(1-s.haircut)-spent
            max_gap=max(max_gap,-liquidity)
            any_breach|=liquidity<0;any_reserve|=liquidity<TARGET_RESERVE_USD
            day_buckets[day].append(liquidity)
        # Market mark-to-market loss excludes operating outflows to avoid conflating the risks.
        losses.append(INITIAL_STABLE_USD+INITIAL_VOLATILE_USD-(stable+volatile))
        terminal_liquidity.append(liquidity);gaps.append(max_gap);breach+=any_breach;reserve+=any_reserve
    var=quantile(losses,.95); tail=sorted(losses)[-max(1,math.ceil(.05*paths)):]
    return {'scenario':asdict(s),'paths':paths,'days':days,'seed':seed,
            'market_loss_var95_usd':round(var,2),'market_loss_es95_usd':round(sum(tail)/len(tail),2),
            'any_day_cash_shortfall_pct':round(100*breach/paths,2),'any_day_reserve_breach_pct':round(100*reserve/paths,2),
            'terminal_liquidity_p05_usd':round(quantile(terminal_liquidity,.05),2),
            'peak_shortfall_p95_usd':round(quantile(gaps,.95),2),
            'liquidity_path':[{'day':i+1,'p05':round(quantile(v,.05),2),'median':round(quantile(v,.5),2),'p95':round(quantile(v,.95),2)} for i,v in enumerate(day_buckets)]}
def report(paths=10000):
    return {'scope':'Synthetic illustrative assumptions, not calibrated to historical data or a real portfolio. No forecast or trading advice.','initial_stable_usd':INITIAL_STABLE_USD,'initial_volatile_usd':INITIAL_VOLATILE_USD,'reserve_target_usd':TARGET_RESERVE_USD,'scenarios':[simulate(s,paths=paths) for s in SCENARIOS]}
if __name__=='__main__':print(json.dumps(report(),indent=2))
