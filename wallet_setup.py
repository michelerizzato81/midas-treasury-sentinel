"""Explicit TESTNET-only commissioning. New registry designates a public reviewer;
only reviewer-signed approval changes state. No production funds or transfers.
The disposable rehearsal is explicitly automated, never human wallet approval.
"""
import argparse,datetime as dt,hashlib,json,os,subprocess,sys,time
from pathlib import Path
import requests
from stellar_sdk import Keypair,Network,SorobanServer,TransactionBuilder,TransactionEnvelope,scval,xdr
from stellar_sdk.soroban_rpc import AuthMode,GetTransactionStatus
from wallet_review import NET,RPC,WALLET_REGISTRY_WASM,inspect_registry,prepare,verify_signed
from review_bridge import sample,build_bundle,verify_bundle
from portfolio import valid_account
ROOT=Path(__file__).resolve().parent
def run(wasm_path,output,reviewer_public=None,rehearse=False,prior_upload=None):
    if rehearse==bool(reviewer_public):raise ValueError('choose exactly one: rehearsal or public reviewer')
    output=Path(output)
    if output.exists():raise FileExistsError('refusing to overwrite proof')
    wasm=Path(wasm_path).read_bytes()
    if hashlib.sha256(wasm).hexdigest()!=WALLET_REGISTRY_WASM:raise ValueError('unrecognized registry Wasm')
    rpc=SorobanServer(RPC)
    if rpc.get_network().passphrase!=NET or NET!=Network.TESTNET_NETWORK_PASSPHRASE:raise ValueError('wrong network')
    operator=Keypair.random();reviewer=Keypair.random() if rehearse else None
    address=reviewer.public_key if rehearse else reviewer_public
    if not valid_account(address):raise ValueError('valid public G address required')
    if not rehearse:rpc.load_account(address) # Never fund a supplied user address implicitly.
    report={'network':NET,'scope':'Testnet attestation only; no token transfer. '+('Disposable automated external signing rehearsal, not a human wallet.' if rehearse else 'Human approval pending; reviewer only designated, not authorized.'),'operator':operator.public_key,'reviewer':address,'wasm_sha256':WALLET_REGISTRY_WASM,'transactions':{},'human_signed':False}
    def save():
        t=output.with_suffix('.tmp');t.write_text(json.dumps(report,indent=2)+'\n');os.replace(t,output)
    save()
    for k in [operator]+([reviewer] if rehearse else []):
        requests.get('https://friendbot.stellar.org/',params={'addr':k.public_key},timeout=30).raise_for_status()
    def builder(k):return TransactionBuilder(rpc.load_account(k.public_key),NET,base_fee=1000).set_timeout(120)
    def send(name,tx):
        h=tx.hash_hex();report['transactions'][name]={'hash':h,'fee_stroops':tx.transaction.fee,'status':'SUBMISSION_ATTEMPTED'};save()
        try:rpc.send_transaction(tx)
        except Exception:pass # Never resend on ambiguity.
        for _ in range(25):
            try:
                r=rpc.get_transaction(h)
                if r.status!=GetTransactionStatus.NOT_FOUND:break
            except Exception:pass
            time.sleep(2)
        else:raise RuntimeError('Unknown outcome: '+h)
        report['transactions'][name].update(status=r.status.value,ledger=r.ledger);save()
        if r.status!=GetTransactionStatus.SUCCESS:raise RuntimeError('transaction failed: '+h)
        print(name,h,r.ledger,file=sys.stderr,flush=True)
    def signed_operator(name,tx,key,cap=100_000_000):
        sim=rpc.simulate_transaction(tx,auth_mode=AuthMode.RECORD,use_upgraded_auth=False)
        if sim.error or not sim.results:raise ValueError('simulation rejected: '+str(sim.error))
        predicted=scval.to_native(sim.results[0].xdr)
        tx=rpc.prepare_transaction(tx,sim,use_upgraded_auth=False)
        if any(e.credentials.type!=xdr.SorobanCredentialsType.SOROBAN_CREDENTIALS_SOURCE_ACCOUNT for e in tx.transaction.operations[0].auth):raise ValueError('unexpected signer role')
        if not 0<tx.transaction.fee<=cap:raise ValueError('fee cap exceeded')
        tx.sign(key);send(name,tx);return predicted
    if prior_upload:
        proof=json.loads(Path(prior_upload).read_text());h=proof['transactions']['upload']
        if proof['network']!=NET or proof['wasm_sha256']!=WALLET_REGISTRY_WASM:raise ValueError('wrong upload evidence')
        r=rpc.get_transaction(h['hash'])
        if r.status!=GetTransactionStatus.SUCCESS or r.ledger!=h['ledger']:raise ValueError('upload not verified')
        uploaded=bytes.fromhex(WALLET_REGISTRY_WASM);report['transactions']['prior_upload']=h;save()
    else:
        uploaded=signed_operator('upload',builder(operator).append_upload_contract_wasm_op(wasm).build(),operator,1_000_000_000)
        if uploaded.hex()!=WALLET_REGISTRY_WASM:raise ValueError('unexpected uploaded hash')
    contract=signed_operator('deploy',builder(operator).append_create_contract_op(uploaded,operator.public_key,constructor_args=[scval.to_address(operator.public_key),scval.to_address(address),scval.to_int128(10_000_000)]).build(),operator).address
    report['contract_id']=contract
    ledger=rpc.get_latest_ledger().sequence;fixture=sample();bundle=build_bundle(fixture,fixture['observed_at'],contract,address,ledger,ledger+7200)
    report['agent_bundle']=bundle;save()
    p=bundle['body'];pid=signed_operator('propose',builder(operator).append_invoke_contract_function_op(contract,'propose',[scval.to_bytes(bytes.fromhex(verify_bundle(bundle))),scval.to_address(address),scval.to_int128(p['amount_stroops']),scval.to_uint32(p['expiry_ledger'])]).build(),operator)
    if pid!=0:raise ValueError('unexpected proposal ID')
    report['pending']=inspect_registry(rpc,bundle,address);save()
    if report['pending']['state']!='Pending':raise ValueError('not pending')
    if not rehearse:return report # user-approved external signer can prepare a fresh XDR later
    package=prepare(bundle,address,rpc)
    # Isolated disposable signer process, secret passed in process-local stdin only.
    payload=json.dumps({'seed':reviewer.secret,'package':package,'bundle':bundle})
    signed=subprocess.run([sys.executable,str(ROOT/'wallet_demo_signer.py')],input=payload,text=True,capture_output=True,check=True,timeout=20).stdout.strip()
    verified=verify_signed(bundle,package,signed,address)
    report['external_signature']=verified;report['unsigned_package']=package;save()
    tx=TransactionEnvelope.from_xdr(signed,NET)
    # Explicitly limited to generated disposable reviewer in rehearsal mode.
    send('approve',tx)
    report['approved']=inspect_registry(rpc,bundle,address);save()
    if report['approved']['state']!='Approved':raise ValueError('approval state not verified')
    signed_operator('revoke',builder(reviewer).append_invoke_contract_function_op(contract,'revoke',[scval.to_uint64(0)]).build(),reviewer)
    report['revoked']=inspect_registry(rpc,bundle,address)
    if report['revoked']['state']!='Revoked':raise ValueError('revocation state not verified')
    report['completed_at']=dt.datetime.now(dt.timezone.utc).isoformat();save();return report
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('wasm');p.add_argument('output');m=p.add_mutually_exclusive_group(required=True);m.add_argument('--rehearse',action='store_true');m.add_argument('--reviewer');p.add_argument('--prior-upload');a=p.parse_args()
    print(json.dumps(run(a.wasm,a.output,a.reviewer,a.rehearse,a.prior_upload),indent=2))
