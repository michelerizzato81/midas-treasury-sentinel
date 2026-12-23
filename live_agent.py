"""One real read-only agent evaluation on a bounded, explicitly retrospective test fixture."""
import json,urllib.request,datetime as dt
from pathlib import Path
from agent import SentinelAgent
from sentinel import address_ok,asset
ROOT='https://horizon-testnet.stellar.org'
def response(path):
    with urllib.request.urlopen(urllib.request.Request(ROOT+path,headers={'Accept':'application/json'}),timeout=15) as r:
        return json.load(r),r.headers.get('Latest-Ledger')
def run(fixture):
    if fixture['mode']!='LIVE TESTNET / RETROSPECTIVE FIXTURE': raise ValueError('wrong fixture')
    account=fixture['recipient']
    if not address_ok(account): raise ValueError('invalid account')
    root,_=response('/')
    if root['network_passphrase']!='Test SDF Network ; September 2015': raise ValueError('wrong network')
    data,header=response('/accounts/'+account)
    if data['account_id']!=account or not header: raise ValueError('missing ledger or identity')
    ledger=int(header); ld,_=response('/ledgers/'+header)
    if ld['sequence']!=ledger: raise ValueError('ledger mismatch')
    key=fixture['observed_asset']
    matches=[b for b in data['balances'] if asset(b)==key and b.get('is_authorized') is True]
    # Nominal authorized trustline amount, not transferable liquidity, no valuation.
    balances={key:matches[0]['balance']} if len(matches)==1 else {}
    agent=SentinelAgent({}, max_age_seconds=120)
    e={'mode':'STELLAR_TESTNET','ledger':ledger,'observed_at':ld['closed_at'],'complete':ledger>=fixture['transaction_ledger'],'balances':balances,'reconciliation':fixture['reconciliation']}
    r=agent.review(e,now=dt.datetime.now(dt.timezone.utc).isoformat())
    return {'mode':'LIVE TESTNET / BOUNDED HISTORICAL FIXTURE REVIEW','account_ledger':ledger,'account_ledger_closed_at':ld['closed_at'],'transaction_ledger':fixture['transaction_ledger'],'asset_balance_scope':'single observed asset, authorized trustline only; no reserve threshold configured','balance_observed':bool(balances),'report':r,'query':agent.query('why?'),'limitations':'Retrospective payment fixture; not a new account-wide reconciliation, no actual reserve-policy evaluation or financial action.'}
if __name__=='__main__': print(json.dumps(run(json.loads(Path('LIVE_TESTNET.json').read_text())),indent=2))
