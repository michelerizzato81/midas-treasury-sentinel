"""Read-only Stellar testnet reconciliation; no signing or fund movement."""
import argparse, base64, binascii, datetime as dt, json, re, urllib.request, urllib.parse
from decimal import Decimal
from collections import Counter

def address_ok(s):
    try:
        if not isinstance(s,str) or not re.fullmatch(r'G[A-Z2-7]{55}',s): return False
        raw=base64.b32decode(s)
        return len(raw)==35 and raw[0]==48 and binascii.crc_hqx(raw[:-2],0).to_bytes(2,'little')==raw[-2:]
    except (ValueError,TypeError): return False

def amount(s):
    if not isinstance(s,str) or not re.fullmatch(r'(?:0|[1-9][0-9]{0,11})(?:\.[0-9]{1,7})?',s): raise ValueError('invalid amount')
    v=Decimal(s)
    if v<=0 or v>Decimal('922337203685.4775807'): raise ValueError('amount out of range')
    return v

def asset(p):
    return 'XLM' if p.get('asset_type')=='native' else f"{p.get('asset_code')}:{p.get('asset_issuer')}"

def reconcile(invoices, payments, destination, *, source_complete=True):
    ids=Counter(i['memo'] for i in invoices)
    if any(n!=1 for n in ids.values()): raise ValueError('duplicate invoice reference')
    for i in invoices: amount(i['amount'])
    by_memo={i['memo']:i for i in invoices}
    seen={}; accepted={}; alerts=[]; conflicted=set()
    for p in payments:
        ident=p.get('id')
        if not ident: alerts.append({'kind':'missing_operation_id'}); continue
        if ident in seen:
            if seen[ident]!=p:
                conflicted.add(ident); alerts.append({'kind':'conflicting_replay','id':ident})
            continue
        seen[ident]=p
        if p.get('type')!='payment' or p.get('transaction_successful') is not True: continue
        if p.get('to')!=destination: continue
        memo=p.get('memo') if p.get('memo_type')=='text' else None
        i=by_memo.get(memo)
        if not i: alerts.append({'kind':'unmatched_incoming','id':ident}); continue
        try: valid=amount(p.get('amount'))==amount(i['amount']) and asset(p)==i['asset']
        except ValueError: valid=False
        if not valid: alerts.append({'kind':'amount_or_asset_mismatch','invoice':memo,'id':ident}); continue
        accepted.setdefault(memo,[]).append(p)
    rows=[]
    for i in invoices:
        hits=[p for p in accepted.get(i['memo'],[]) if p['id'] not in conflicted]
        issues=[a for a in alerts if a.get('invoice')==i['memo']]
        status='UNKNOWN' if not source_complete or conflicted else 'REVIEW' if issues or len(hits)>1 else 'MATCHED' if len(hits)==1 else 'OPEN'
        if len(hits)>1: alerts.append({'kind':'multiple_exact_payments','invoice':i['memo']})
        rows.append({**i,'status':status,'evidence':[{'operation_id':p['id'],'tx_hash':p.get('transaction_hash')} for p in hits]})
    return {'source_complete':source_complete and not conflicted,'invoices':rows,'alerts':alerts,
            'next_action':'INSPECT EVIDENCE' if alerts or not source_complete else 'CONTINUE REVIEW',
            'execution':'DISABLED'}

def get_json(url):
    req=urllib.request.Request(url,headers={'Accept':'application/json','User-Agent':'MIDAS-Stellar-Sentinel/0.1'})
    with urllib.request.urlopen(req,timeout=12) as res: return json.load(res)

def fetch_testnet(account, max_pages=3, getter=get_json):
    if not address_ok(account): raise ValueError('invalid Stellar public account')
    root='https://horizon-testnet.stellar.org'
    url=f'{root}/accounts/{account}/payments?order=desc&limit=50'
    payments=[]; cursor=None; txs={}
    for _ in range(max_pages):
        records=getter(url)['_embedded']['records']
        if not records: return payments,True
        for p in records:
            if p.get('type')!='payment' or p.get('to')!=account: continue
            h=p.get('transaction_hash','')
            if not re.fullmatch(r'[0-9a-f]{64}',h): raise ValueError('invalid transaction hash')
            if h not in txs: txs[h]=getter(f'{root}/transactions/{h}')
            tx=txs[h]
            if tx.get('hash')!=h: raise ValueError('transaction hash mismatch')
            payments.append({**p,'memo':tx.get('memo'),'memo_type':tx.get('memo_type'),'transaction_successful':tx.get('successful')})
        if len(records)<50: return payments,True
        new=records[-1]['paging_token']
        if new==cursor: raise ValueError('pagination stalled')
        cursor=new; url=f'{root}/accounts/{account}/payments?order=desc&limit=50&cursor='+urllib.parse.quote(str(cursor),safe='')
    return payments,False

def demo():
    d='DEMO_TREASURY'; issuer='DEMO_ISSUER'; coin='USDC:'+issuer
    invoices=[{'memo':'INV-2601','amount':'128.50','asset':coin,'description':'Wholesale supplies'},
              {'memo':'INV-2602','amount':'249.00','asset':coin,'description':'Service invoice'},
              {'memo':'INV-2603','amount':'75.00','asset':coin,'description':'Purchase order'},
              {'memo':'INV-2604','amount':'42.00','asset':coin,'description':'Delivery'}]
    def p(i,m,a,iss=issuer): return dict(id=str(i),type='payment',transaction_successful=True,to=d,memo=m,memo_type='text',amount=a,asset_type='credit_alphanum4',asset_code='USDC',asset_issuer=iss,transaction_hash='DEMO-'+str(i))
    pays=[p(1,'INV-2601','128.50'),p(2,'INV-2602','249.00','LOOKALIKE'),p(3,'INV-2603','75.00'),p(4,'INV-2603','75.00'),p(5,'OTHER','10.00')]
    return {'mode':'SYNTHETIC FIXTURE','destination':d,**reconcile(invoices,pays,d)}

def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--testnet-account'); parser.add_argument('--invoices'); args=parser.parse_args()
    if args.testnet_account:
        if not args.invoices: parser.error('--invoices required')
        with open(args.invoices) as f: inv=json.load(f)
        try: p,complete=fetch_testnet(args.testnet_account); report=reconcile(inv,p,args.testnet_account,source_complete=complete)
        except Exception as e: report={'source_complete':False,'next_action':'INSPECT EVIDENCE','error':type(e).__name__,'execution':'DISABLED','invoices':[],'alerts':[]}
        report={'mode':'STELLAR TESTNET READ-ONLY',**report}
    else: report=demo()
    print(json.dumps(report,indent=2))
if __name__=='__main__': main()
