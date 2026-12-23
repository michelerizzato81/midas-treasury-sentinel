"""Reproduce a public Stellar TESTNET historical payment, with retrospective invoice fixture."""
import json,sys,datetime as dt
from concurrent.futures import ThreadPoolExecutor
from sentinel import get_json, address_ok, asset, reconcile
ROOT='https://horizon-testnet.stellar.org'
def probe(opid,expected_hash,recipient):
    if not opid.isdigit() or len(expected_hash)!=64 or not address_ok(recipient): raise ValueError('bad test input')
    paths={'root':'/','operation':'/operations/'+opid,'transaction':'/transactions/'+expected_hash,'account':'/accounts/'+recipient,'payments':'/accounts/'+recipient+'/payments?order=desc&limit=50'}
    with ThreadPoolExecutor(max_workers=5) as pool:
        results=dict(zip(paths,pool.map(lambda path:get_json(ROOT+path),paths.values())))
    o=results['operation']; t=results['transaction']; a=results['account']; root=results['root']
    assert root['network_passphrase']=='Test SDF Network ; September 2015'
    assert o['id']==opid and o['transaction_hash']==expected_hash and o['type']=='payment'
    assert t['hash']==expected_hash and t['successful'] is True and o['transaction_successful'] is True
    assert a['account_id']==recipient and o['to']==recipient
    assert t['memo_type']=='text' and t['memo']
    listed=next((x for x in results['payments']['_embedded']['records'] if x['id']==opid),None)
    assert listed and all(listed[k]==o[k] for k in ('id','transaction_hash','to','amount','asset_type','type'))
    assert asset(listed)==asset(o)
    fixture={'memo':t['memo'],'amount':o['amount'],'asset':asset(o),'description':'Retrospective test fixture (not a real invoice)'}
    normalized={**o,'memo':t['memo'],'memo_type':t['memo_type'],'transaction_successful':t['successful']}
    report=reconcile([fixture],[normalized],recipient)
    assert report['invoices'][0]['status']=='MATCHED'
    return {'mode':'LIVE TESTNET / RETROSPECTIVE FIXTURE','observed_at':dt.datetime.now(dt.timezone.utc).isoformat(),'network_passphrase':root['network_passphrase'],'horizon_history_latest_ledger':root.get('history_latest_ledger'),'transaction_ledger':t['ledger'],'operation_id':o['id'],'transaction_hash':t['hash'],'recipient':recipient,'payment_created_at':o['created_at'],'observed_asset':asset(o),'observed_amount':o['amount'],'checks':{'network_testnet':True,'operation_transaction_link':True,'transaction_successful':True,'account_identity':True,'account_payment_listing_consistent':True,'exact_fixture_match':True},'reconciliation':report,'limitations':'Retrospective fixture derived from a public testnet payment; this verifies reading and normalization, not independently issued invoice settlement, full account history or a user-owned wallet.'}
if __name__=='__main__':
    print(json.dumps(probe(*sys.argv[1:]),indent=2))
