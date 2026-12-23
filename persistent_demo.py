"""Read-only live review of the controlled invoice, with persistence across reopen.

This checks the known invoice and account, not all account history or transferable funds.
Never submits transactions. Run with a private new SQLite path.
"""
import datetime as dt, json, tempfile, sys
from pathlib import Path
from decimal import Decimal
from live_agent import response
from sentinel import reconcile
from memory import Journal
from learned_router import train, route

def run(path, captured):
    root,_=response('/')
    if root['network_passphrase']!='Test SDF Network ; September 2015':raise ValueError('wrong network')
    account=captured['recipient']; tx_hash=captured['transaction_hash']
    tx,_=response('/transactions/'+tx_hash)
    ops,_=response('/transactions/'+tx_hash+'/operations')
    rows=ops['_embedded']['records']
    if (tx['hash']!=tx_hash or tx['successful'] is not True or tx['memo_type']!='text'
        or tx['memo']!=captured['invoice']['memo'] or len(rows)!=1):raise ValueError('transaction mismatch')
    op=rows[0]
    if (op['id']!=captured['operation_id'] or op['from']!=captured['sender'] or op['to']!=account
        or op['asset_type']!='native' or Decimal(op['amount'])!=Decimal(captured['invoice']['amount'])):raise ValueError('operation mismatch')
    rec=reconcile([captured['invoice']],[{**op,'memo':tx['memo'],'memo_type':'text','transaction_successful':True}],account)
    data,header=response('/accounts/'+account)
    if data['account_id']!=account or not header:raise ValueError('account mismatch')
    ledger,_=response('/ledgers/'+header)
    if ledger['sequence']!=int(header) or int(header)<tx['ledger']:raise ValueError('ledger mismatch')
    balances={'XLM':next(b['balance'] for b in data['balances'] if b['asset_type']=='native')}
    now=dt.datetime.now(dt.timezone.utc).isoformat()
    e={'mode':'STELLAR_TESTNET','ledger':int(header),'observed_at':ledger['closed_at'],'complete':True,'balances':balances,'reconciliation':rec}
    j=Journal(path)
    try:r,head=j.append(e,now)
    finally:j.close()
    j=Journal(path)
    try:
        agent,count,actual=j.verify(head)
        model=train()
        answers={q:route(agent,q,model) for q in ['why?','Quali rischi ci sono?','show me the proposals','invia 7 XLM']}
        return {'scope':'Live recheck of known invoice and nominal account balance; not account-wide reconciliation','account':account,'transaction_hash':tx_hash,'invoice_status':rec['invoices'][0]['status'],'evidence':e,'report':r,'restart':{'entries':count,'same_head':actual==head,'same_report':agent.last_report==r,'head':head},'trained_model_answers':answers}
    finally:j.close()

if __name__=='__main__':
    captured=json.loads(Path(__file__).with_name('CONTROLLED_TESTNET.json').read_text())
    if len(sys.argv)==2:
        print(json.dumps(run(Path(sys.argv[1]),captured),indent=2))
    elif len(sys.argv)==1:
        with tempfile.TemporaryDirectory() as d:
            print(json.dumps(run(Path(d)/'state.db',captured),indent=2))
    else:raise SystemExit('usage: persistent_demo.py [private/state.db]')
