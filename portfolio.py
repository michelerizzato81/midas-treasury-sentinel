"""Read-only public Testnet accounts, exact stroops, persistent observations.
No arbitrary HTTP endpoint, keys, transactions, or trading functionality.
"""
import base64,binascii,datetime as dt,hashlib,json,sqlite3
from decimal import Decimal
from pathlib import Path
from monitor import fetch,open_writer,ROOT
STATE=Path.home()/'.local/state/midas-stellar/portfolio.sqlite3'
HORIZON='https://horizon-testnet.stellar.org'
MARKET='https://api.kraken.com/0/public/Ticker?pair=XLMUSD'
UNIT=10_000_000
MAX_ACCOUNTS=20
def valid_account(s):
    if not isinstance(s,str) or len(s)!=56 or not s.startswith('G') or s!=s.upper():return False
    try:
        b=base64.b32decode(s)
        return len(b)==35 and b[0]==48 and binascii.crc_hqx(b[:-2],0).to_bytes(2,'little')==b[-2:]
    except Exception:return False
def watchlist(config=None):
    if config is None:
        p=json.loads((ROOT/'CONTROLLED_TESTNET.json').read_text())
        config={'sender':p['sender'],'recipient':p['recipient']}
    if not isinstance(config,dict) or not 1<=len(config)<=MAX_ACCOUNTS:raise ValueError('1-20 accounts required')
    if any(not isinstance(k,str) or not 1<=len(k)<=48 or not valid_account(v) for k,v in config.items()) or len(set(config.values()))!=len(config):raise ValueError('invalid or duplicate public account')
    return config
def integer(x):
    if type(x) is not int or not 0<=x<=2**63-1:raise ValueError('invalid integer')
    return x
def stroops(x):
    if not isinstance(x,str):raise ValueError('expected decimal string')
    v=Decimal(x)*UNIT
    if not v.is_finite() or v!=v.to_integral_value():raise ValueError('invalid balance precision')
    return integer(int(v))
def ledger(getter):
    d=getter(HORIZON+'/ledgers?order=desc&limit=1')['_embedded']['records'][0]
    return integer(d['sequence']),integer(d['base_reserve_in_stroops'])
def account(getter,address,sequence,base):
    d=getter(HORIZON+'/accounts/'+address)
    if d['account_id']!=address or integer(d['last_modified_ledger'])>sequence:raise ValueError('inconsistent account')
    native=[b for b in d['balances'] if b['asset_type']=='native']
    if len(native)!=1:raise ValueError('expected one native balance')
    n=native[0];b=stroops(n['balance']);l=stroops(n['selling_liabilities'])
    entries=2+integer(d['subentry_count'])+integer(d['num_sponsoring'])-integer(d['num_sponsored'])
    if entries<0:raise ValueError('invalid reserve count')
    reserve=entries*base
    return {'status':'OBSERVED','address':address,'balance':b,'selling_liabilities':l,'reserve':reserve,'available':b-l-reserve,'issued_asset_count':len(d['balances'])-1,'ledger':sequence}
def market(getter):
    try:
        x=getter(MARKET)
        if x['error'] or len(x['result'])!=1:raise ValueError()
        key,d=next(iter(x['result'].items()))
        if key not in ('XXLMZUSD','XLMUSD'):raise ValueError()
        p=Decimal(d['c'][0])
        if not p.is_finite() or not p>0:raise ValueError()
        return {'status':'OBSERVED','last_trade_usd':str(p),'pair':'XLM/USD','source':'Kraken public ticker','scope':'Mainnet market reference only; Testnet tokens have no economic value. Trade timestamp not provided.'}
    except Exception:return {'status':'UNAVAILABLE','source':'Kraken public ticker'}
def forecast(observations):
    """Daily sampled balances, consecutive dates only; empirical scenarios, not probabilities."""
    dates={}
    for t,b in observations:dates[dt.datetime.fromisoformat(t).date()]=b
    days=sorted(dates)
    # Use only the uninterrupted latest segment, never bridge missing days.
    for i in range(len(days)-1,0,-1):
        if (days[i]-days[i-1]).days!=1:days=days[i:];break
    if len(days)<8:return {'status':'INSUFFICIENT_HISTORY','days':len(days),'required':8}
    changes=[dates[b]-dates[a] for a,b in zip(days,days[1:])]
    ordered=sorted(changes);n=len(ordered);drift=ordered[n//2] if n%2 else int(Decimal(ordered[n//2-1]+ordered[n//2])/2);adverse=min(0,min(changes));last=dates[days[-1]]
    return {'status':'SCENARIO','days':len(days),'daily_changes':changes,'last_available':last,'median_daily_change':drift,'worst_daily_change':adverse,'base_7d':last+7*drift,'adverse_7d':last+7*adverse,'scope':'Linear extrapolation of observed native liquidity; no probability or calibrated prediction.'}
def digest(evidence):return hashlib.sha256(json.dumps(evidence,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def analyst(evidence):
    if any(x['status']!='OBSERVED' for x in evidence['accounts'].values()):return 'ABSTAIN'
    if any(x['available']<0 for x in evidence['accounts'].values()):return 'REVIEW'
    if any(x.get('adverse_7d',0)<0 for x in evidence['forecast'].values()):return 'REVIEW'
    if any(x['status']!='SCENARIO' for x in evidence['forecast'].values()):return 'WATCH'
    return 'WATCH'
def independent_review(evidence,decision,commitment):
    # Re-evaluate raw components independently: no permission to approve or execute.
    if digest(evidence)!=commitment:return 'REJECT_EVIDENCE'
    for x in evidence['accounts'].values():
        if x['status']!='OBSERVED':
            if decision!='ABSTAIN':return 'VETO'
            continue
        if x['balance']!=x['reserve']+x['selling_liabilities']+x['available']:return 'REJECT_EVIDENCE'
    if set(evidence['accounts'])!=set(evidence['forecast']):return 'REJECT_EVIDENCE'
    for label,f in evidence['forecast'].items():
        if f['status']=='SCENARIO':
            c=sorted(f['daily_changes']);n=len(c)
            if n<7 or f['days']!=n+1 or f['last_available']!=evidence['accounts'][label]['available']:return 'REJECT_EVIDENCE'
            middle=c[n//2] if n%2 else int(Decimal(c[n//2-1]+c[n//2])/2)
            worst=min(0,c[0])
            if (f['median_daily_change'],f['worst_daily_change'],f['base_7d'],f['adverse_7d'])!=(middle,worst,f['last_available']+7*middle,f['last_available']+7*worst):return 'REJECT_EVIDENCE'
    expected='ABSTAIN' if not all(x['status']=='OBSERVED' for x in evidence['accounts'].values()) else 'REVIEW' if any(x['balance']<x['reserve']+x['selling_liabilities'] for x in evidence['accounts'].values()) or any(x.get('adverse_7d',0)<0 for x in evidence['forecast'].values()) else 'WATCH'
    return 'CONCUR' if decision==expected else 'VETO'
def run(path=STATE,getter=fetch,config=None,now=None):
    accounts=watchlist(config);now=now or dt.datetime.now(dt.timezone.utc).isoformat()
    obs={}
    try:
        seq,base=ledger(getter)
        if base<=0:raise ValueError('invalid reserve')
        for label,address in accounts.items():
            try:obs[label]=account(getter,address,seq,base)
            except Exception:obs[label]={'status':'UNAVAILABLE','address':address}
        end_seq,end_base=ledger(getter)
        if end_base!=base or end_seq<seq:raise ValueError('reserve changed or ledger regressed')
    except Exception:obs={k:{'status':'UNAVAILABLE','address':v} for k,v in accounts.items()}
    quote=market(getter);db=open_writer(path)
    try:
        with db:
            db.execute('CREATE TABLE IF NOT EXISTS frames (checked_at TEXT PRIMARY KEY, payload TEXT NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS daily (address TEXT, day TEXT, checked_at TEXT, available INTEGER, ledger INTEGER, PRIMARY KEY(address,day))')
            forecasts={}
            for label,x in obs.items():
                if x['status']=='OBSERVED':
                    previous=db.execute('SELECT MAX(ledger) FROM daily WHERE address=?',(x['address'],)).fetchone()[0]
                    if previous is not None and x['ledger']<previous:
                        # Testnet resets or ledger regressions invalidate accumulated history.
                        db.execute('DELETE FROM daily WHERE address=?',(x['address'],))
                    day=dt.datetime.fromisoformat(now).date().isoformat()
                    db.execute('INSERT OR REPLACE INTO daily VALUES (?,?,?,?,?)',(x['address'],day,now,x['available'],x['ledger']))
                    db.execute('DELETE FROM daily WHERE address=? AND day NOT IN (SELECT day FROM daily WHERE address=? ORDER BY day DESC LIMIT 31)',(x['address'],x['address']))
                    hist=db.execute('SELECT checked_at,available FROM daily WHERE address=? ORDER BY day',(x['address'],)).fetchall()
                    forecasts[label]=forecast(hist)
                else:forecasts[label]={'status':'UNAVAILABLE'}
            # Remove historical accounts that were explicitly removed from the bounded watchlist.
            db.execute('DELETE FROM daily WHERE address NOT IN ('+','.join('?' for _ in accounts)+')',tuple(accounts.values()))
            evidence={'checked_at':now,'network':'Stellar Testnet','accounts':obs,'forecast':forecasts,'market':quote,'scope':'Native classic-account liquidity only; reserve estimate excludes fee, no atomic multi-account snapshot; no asset valuation.'}
            h=digest(evidence);decision=analyst(evidence);review=independent_review(evidence,decision,h)
            out={'evidence':evidence,'digest':h,'analyst':decision,'reviewer':review,'execution':'DISABLED'}
            db.execute('INSERT OR REPLACE INTO frames VALUES (?,?)',(now,json.dumps(out,allow_nan=False)))
            db.execute('DELETE FROM frames WHERE checked_at NOT IN (SELECT checked_at FROM frames ORDER BY checked_at DESC LIMIT 1000)')
    finally:db.close()
    return out
def snapshot(path=STATE):
    path=Path(path)
    if not path.is_file() or path.is_symlink():return {'status':'NOT_STARTED'}
    try:
        db=sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=2)
        try:row=db.execute('SELECT payload FROM frames ORDER BY checked_at DESC LIMIT 1').fetchone()
        finally:db.close()
        if not row:return {'status':'NOT_STARTED'}
        out=json.loads(row[0]);e=out['evidence']
        if independent_review(e,out['analyst'],out['digest'])!=out['reviewer'] or out['reviewer']!='CONCUR' or out['execution']!='DISABLED':return {'status':'INVALID'}
        age=(dt.datetime.now(dt.timezone.utc)-dt.datetime.fromisoformat(e['checked_at'])).total_seconds()
        return {'status':'FRESH' if 0<=age<=900 else 'STALE',**out}
    except Exception:return {'status':'UNAVAILABLE'}
if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--watchlist',type=Path);args=parser.parse_args()
    default=Path.home()/'.config/midas-stellar/watchlist.json';p=args.watchlist or (default if default.is_file() else None)
    print(json.dumps(run(config=json.loads(p.read_text()) if p else None),indent=2))
