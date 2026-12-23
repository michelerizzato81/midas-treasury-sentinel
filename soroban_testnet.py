"""One disposable, Testnet-only deployment and approval lifecycle. No token calls."""
import argparse, datetime as dt, hashlib, json, os, time
from pathlib import Path
import requests
from stellar_sdk import Address, Keypair, Network, SorobanServer, TransactionBuilder, auth, scval, xdr
from stellar_sdk.soroban_rpc import AuthMode, GetTransactionStatus, SendTransactionStatus

RPC='https://soroban-testnet.stellar.org'
NET=Network.TESTNET_NETWORK_PASSPHRASE
FEE_CAP=100_000_000  # 10 faucet Testnet XLM per non-upload transaction
UPLOAD_CAP=1_000_000_000  # 100 faucet Testnet XLM, bounded Wasm storage fee

def run(wasm_path, output, existing_upload=None, agent_bridge=False):
    if not __debug__: raise RuntimeError('Assertions required')
    output=Path(output)
    if output.exists(): raise FileExistsError('Refusing to overwrite previous deployment evidence')
    rpc=SorobanServer(RPC)
    if rpc.get_network().passphrase!=NET or NET!='Test SDF Network ; September 2015':raise RuntimeError('Network mismatch')
    wasm=Path(wasm_path).read_bytes()
    if wasm[:4]!=b'\0asm':raise ValueError('not Wasm')
    operator,reviewer=Keypair.random(),Keypair.random()
    report={'network':NET,'rpc':RPC,'started_at':dt.datetime.now(dt.timezone.utc).isoformat(),'wasm_sha256':hashlib.sha256(wasm).hexdigest(),'operator':operator.public_key,'reviewer':reviewer.public_key,'transactions':{},'checks':{},'scope':'Disposable Testnet accounts only; no token transfers. Negative cases use enforcing auth or recording policy RPC simulations as individually labeled; not submitted transactions.'}
    def save():
        temp=output.with_suffix('.tmp')
        temp.write_text(json.dumps(report,indent=2)+'\n')
        os.replace(temp,output)
    save()
    for k in (operator,reviewer):
        r=requests.get('https://friendbot.stellar.org/',params={'addr':k.public_key},timeout=30);r.raise_for_status()
    def builder(k):
        return TransactionBuilder(rpc.load_account(k.public_key),NET,base_fee=1000).set_timeout(120)
    def simulate(tx,mode=AuthMode.RECORD):
        return rpc.simulate_transaction(tx,auth_mode=mode,use_upgraded_auth=False)
    def value(sim):
        if sim.error or not sim.results:
            for event in sim.events or []:
                try: print('diagnostic',xdr.DiagnosticEvent.from_xdr(event),flush=True)
                except Exception: pass
            raise RuntimeError('Simulation failed: '+str(sim.error))
        return scval.to_native(sim.results[0].xdr)
    def submit(name,tx,k,authorized=()):
        sim=simulate(tx,AuthMode.RECORD_ALL_NOROOT if name=='deploy' else AuthMode.RECORD); predicted=value(sim)
        tx=rpc.prepare_transaction(tx,sim,use_upgraded_auth=False)
        entries=tx.transaction.operations[0].auth
        signed=[]
        allowed={a.public_key:a for a in authorized}
        for entry in entries:
            c=entry.credentials
            if c.type==xdr.SorobanCredentialsType.SOROBAN_CREDENTIALS_SOURCE_ACCOUNT:
                signed.append(entry);continue
            if c.type!=xdr.SorobanCredentialsType.SOROBAN_CREDENTIALS_ADDRESS:raise RuntimeError('Unexpected auth credential type')
            address=Address.from_xdr_sc_address(c.address.address).address
            if address not in allowed:raise RuntimeError('Unexpected signer required: '+address)
            signed.append(auth.authorize_entry(entry,allowed[address],sim.latest_ledger+120,NET))
        tx.transaction.operations[0].auth=signed
        if tx.transaction.fee>(UPLOAD_CAP if name=='upload' else FEE_CAP):raise RuntimeError('Fee cap exceeded: '+str(tx.transaction.fee))
        tx.sign(k)
        h=tx.hash_hex();report['transactions'][name]={'hash':h,'status':'submission_attempted','fee_stroops':tx.transaction.fee};save()
        # Never retry a submission. Poll the exact hash if response is uncertain.
        try:
            rpc.send_transaction(tx)
        except Exception:pass
        for i in range(25):
            try:r=rpc.get_transaction(h)
            except Exception:
                time.sleep(2);continue
            if r.status!=GetTransactionStatus.NOT_FOUND:break
            time.sleep(2)
        else:raise RuntimeError('Unknown outcome: '+h)
        report['transactions'][name].update(status=r.status.value,ledger=r.ledger);save()
        if r.status!=GetTransactionStatus.SUCCESS:raise RuntimeError('Transaction failed: '+h)
        print(name,h,r.ledger,flush=True)
        return predicted
    def invoke(k,name,args):
        return builder(k).append_invoke_contract_function_op(contract,name,args).build()
    def read(name,args):
        return value(simulate(invoke(operator,name,args),AuthMode.ENFORCE))
    def reject(name,tx,auth_error=False):
        sim=simulate(tx,AuthMode.ENFORCE if auth_error else AuthMode.RECORD)
        if not sim.error:raise RuntimeError('Unexpected successful simulation: '+name)
        # Authorization failures must be explicit, not inferred from network failure.
        if auth_error and not ('auth' in sim.error.lower() or 'unauthorized' in sim.error.lower()):
            raise RuntimeError('Unclassified error: '+sim.error)
        if not auth_error and 'Auth' in sim.error:raise RuntimeError('Policy test blocked before policy evaluation: '+sim.error)
        report['checks'][name]={'passed':True,'mode':'enforcing authorization simulation' if auth_error else 'recording simulation to reach policy condition','error':sim.error[:1000]};save()
    if existing_upload:
        prior=json.loads(Path(existing_upload).read_text()); uploaded=hashlib.sha256(wasm).digest()
        assert prior['network']==NET and prior['wasm_sha256']==uploaded.hex()
        tx=prior['transactions']['upload']; observed=rpc.get_transaction(tx['hash'])
        assert observed.status==GetTransactionStatus.SUCCESS and observed.ledger==tx['ledger']
        report['transactions']['prior_upload']=tx; save()
    else:
        uploaded=submit('upload',builder(operator).append_upload_contract_wasm_op(wasm).build(),operator)
        assert uploaded==hashlib.sha256(wasm).digest()
    cap=10_000_000
    deployed=submit('deploy',builder(operator).append_create_contract_op(uploaded,operator.public_key,constructor_args=[scval.to_address(operator.public_key),scval.to_address(reviewer.public_key),scval.to_int128(cap)]).build(),operator,(reviewer,operator))
    contract=deployed.address
    report['contract_id']=contract;save()
    chain_ledger=rpc.get_latest_ledger().sequence
    expiry=chain_ledger+1000
    evidence=hashlib.sha256(b'MIDAS controlled testnet approval demonstration').digest()
    proposed_amount=5_000_000
    if agent_bridge:
        from review_bridge import sample,build_bundle,verify_bundle
        fixture=sample(); bundle=build_bundle(fixture,fixture['observed_at'],contract,reviewer.public_key,chain_ledger,expiry)
        evidence=bytes.fromhex(verify_bundle(bundle)); proposed_amount=bundle['body']['amount_stroops']
        report['agent_bundle']=bundle; report['scope']+=' Agent bridge uses synthetic XLM reserve evidence; reviewer signing is automated solely for this disposable test harness, not a human action.';save()
    args=[scval.to_bytes(evidence),scval.to_address(reviewer.public_key),scval.to_int128(proposed_amount),scval.to_uint32(expiry)]
    proposal=submit('propose',invoke(operator,'propose',args),operator)
    assert proposal==0
    pid=[scval.to_uint64(proposal)]
    p=read('get',pid)
    assert p['evidence']==evidence and p['stroops']==proposed_amount and p['recipient'].address==reviewer.public_key and p['expires']==expiry and p['state']==['Pending']
    assert read('is_active',pid) is False
    report['checks']['pending_inactive']=True;save()
    reject('operator_cannot_approve',invoke(operator,'approve',pid),True)
    reject('operator_cannot_revoke',invoke(operator,'revoke',pid),True)
    reject('over_cap',invoke(operator,'propose',[*args[:2],scval.to_int128(cap+1),args[3]]))
    submit('approve',invoke(reviewer,'approve',pid),reviewer)
    assert read('is_active',pid) is True and read('get',pid)['state']==['Approved']
    report['checks']['reviewer_approval_active']=True;save()
    reject('duplicate_approval',invoke(reviewer,'approve',pid))
    submit('revoke',invoke(reviewer,'revoke',pid),reviewer)
    assert read('is_active',pid) is False and read('get',pid)['state']==['Revoked']
    report['checks']['revoked_inactive']=True
    report['completed_at']=dt.datetime.now(dt.timezone.utc).isoformat();save()
    print(json.dumps(report,indent=2),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('wasm');p.add_argument('output');p.add_argument('--existing-upload');p.add_argument('--agent-bridge',action='store_true');a=p.parse_args();run(a.wasm,a.output,a.existing_upload,a.agent_bridge)
