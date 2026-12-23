"""One controlled 7.25 XLM TESTNET-only payment. No reusable keys or mainnet support."""
import datetime as dt, json, os, secrets, time
from pathlib import Path
from decimal import Decimal
import requests
from stellar_sdk import Server, Keypair, TransactionBuilder, Network, Asset
from sentinel import get_json, reconcile

ROOT='https://horizon-testnet.stellar.org'
PASSPHRASE='Test SDF Network ; September 2015'
VALUE='7.25'
def now():return dt.datetime.now(dt.timezone.utc).isoformat()
def xlm_balance(a):return Decimal(next(b['balance'] for b in a['balances'] if b['asset_type']=='native'))
def run(output):
    if not __debug__:raise RuntimeError('optimized Python disables verification assertions; refused')
    if Path(output).exists() or Path(output).with_suffix('.issued.json').exists():raise FileExistsError('existing evidence; do not repeat payment')
    if get_json(ROOT+'/')['network_passphrase']!=PASSPHRASE or Network.TESTNET_NETWORK_PASSPHRASE!=PASSPHRASE:raise ValueError('network guard')
    sender,receiver=Keypair.random(),Keypair.random()
    for k in (sender,receiver):
        r=requests.get('https://friendbot.stellar.org/',params={'addr':k.public_key},timeout=30)
        r.raise_for_status()
    server=Server(ROOT)
    before=get_json(ROOT+'/accounts/'+receiver.public_key)
    memo='MIDAS-'+secrets.token_hex(7)
    inv={'memo':memo,'amount':VALUE,'asset':'XLM','description':'Controlled Testnet invoice, issued before payment','issued_at':now()}
    issued={'network':PASSPHRASE,'invoice':inv,'sender':sender.public_key,'recipient':receiver.public_key,'before_balance':str(xlm_balance(before))}
    # Exclusive durable invoice artifact before building/submitting payment.
    receipt=Path(output).with_suffix('.issued.json')
    with receipt.open('x') as f:
        json.dump(issued,f,indent=2);f.flush();os.fsync(f.fileno())
    pre=get_json(ROOT+'/accounts/'+receiver.public_key+'/payments?order=desc&limit=50')['_embedded']['records']
    assert not any(p.get('type')=='payment' and p.get('to')==receiver.public_key for p in pre)
    tx=TransactionBuilder(server.load_account(sender.public_key),PASSPHRASE,base_fee=100).append_payment_op(destination=receiver.public_key,asset=Asset.native(),amount=VALUE).add_text_memo(memo).set_timeout(90).build()
    tx_hash=tx.hash_hex();tx.sign(sender)
    # Submit once. If response is uncertain, lookup that exact hash, never resubmit.
    try: result=server.submit_transaction(tx)
    except Exception:
        result=None
    t=None
    for _ in range(5):
        try:t=get_json(ROOT+'/transactions/'+tx_hash);break
        except Exception:time.sleep(2)
    if not t: raise RuntimeError('submission outcome unknown; do not retry')
    assert t['hash']==tx_hash and t['successful'] is True and t['memo_type']=='text' and t['memo']==memo
    ops=get_json(ROOT+'/transactions/'+tx_hash+'/operations')['_embedded']['records']
    assert len(ops)==1
    o=ops[0]
    assert o['from']==sender.public_key and o['to']==receiver.public_key and o['asset_type']=='native' and Decimal(o['amount'])==Decimal(VALUE)
    assert dt.datetime.fromisoformat(o['created_at'].replace('Z','+00:00'))>=dt.datetime.fromisoformat(inv['issued_at']).replace(microsecond=0)
    listing=get_json(ROOT+'/accounts/'+receiver.public_key+'/payments?order=desc&limit=50')['_embedded']['records']
    assert any(p['id']==o['id'] and p['transaction_hash']==tx_hash for p in listing)
    after=get_json(ROOT+'/accounts/'+receiver.public_key)
    delta=xlm_balance(after)-xlm_balance(before)
    assert delta==Decimal(VALUE)
    norm={**o,'memo':memo,'memo_type':'text','transaction_successful':t['successful']}
    rec=reconcile([inv],[norm],receiver.public_key)
    assert rec['invoices'][0]['status']=='MATCHED'
    report={**issued,'mode':'CONTROLLED STELLAR TESTNET PAYMENT','observed_at':now(),'transaction_hash':tx_hash,'ledger':t['ledger'],'operation_id':o['id'],'after_balance':str(xlm_balance(after)),'delta_xlm':str(delta),'reconciliation':rec,'checks':{'invoice_created_before_submission':True,'pre_payment_no_incoming_payment':True,'successful_transaction':True,'exact_memo':True,'exact_recipient_amount_native_asset':True,'account_payment_listing':True,'exact_balance_delta':True,'reconciled':True},'limitations':'Faucet-funded disposable Testnet accounts, no real-world value. Private keys live only in this process and are not retained. Payment tool is separate from the read-only agent.'}
    with Path(output).open('x') as f:json.dump(report,f,indent=2)
    print(json.dumps(report,indent=2))
if __name__=='__main__':run('CONTROLLED_TESTNET.json')
