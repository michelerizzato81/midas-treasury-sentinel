"""Public-only, read-only Testnet checks. No signatures, submissions, or secrets."""
import json,sys,hashlib
from pathlib import Path
from stellar_sdk import Address,Network,SorobanServer,TransactionBuilder,scval,xdr
from stellar_sdk.soroban_rpc import AuthMode,GetTransactionStatus

def verify(proof):
    rpc=SorobanServer('https://soroban-testnet.stellar.org')
    net=Network.TESTNET_NETWORK_PASSPHRASE
    if rpc.get_network().passphrase!=net or proof['network']!=net:raise RuntimeError('wrong network')
    contract=proof['contract_id']; operator=proof['operator']; reviewer=proof['reviewer']
    def simulate(src,name,args,mode):
        tx=TransactionBuilder(rpc.load_account(src),net,base_fee=1000).append_invoke_contract_function_op(contract,name,args).set_timeout(90).build()
        return rpc.simulate_transaction(tx,auth_mode=mode,use_upgraded_auth=False)
    pid=[scval.to_uint64(0)]
    reads=simulate(operator,'get',pid,AuthMode.ENFORCE)
    if reads.error:raise RuntimeError(reads.error)
    p=scval.to_native(reads.results[0].xdr)
    inactive=simulate(operator,'is_active',pid,AuthMode.ENFORCE)
    assert not inactive.error and scval.to_native(inactive.results[0].xdr) is False
    assert p['state']==['Revoked'] and p['stroops']==5_000_000 and p['recipient'].address==reviewer
    out={'contract_id':contract,'ledger':inactive.latest_ledger,'state':p['state'][0],'active':False,'proposal_stroops':p['stroops'],'recipient':p['recipient'].address,'evidence_digest':p['evidence'].hex(),'expires':p['expires'],'transactions':{},'policy_checks':{}}
    for name,item in proof['transactions'].items():
        t=rpc.get_transaction(item['hash'])
        assert t.status==GetTransactionStatus.SUCCESS and t.ledger==item['ledger']
        out['transactions'][name]={'hash':item['hash'],'ledger':t.ledger,'status':t.status.value}
    expiry=rpc.get_latest_ledger().sequence+1000
    args=[scval.to_bytes(hashlib.sha256(b'MIDAS policy simulation').digest()),scval.to_address(reviewer),scval.to_int128(10_000_001),scval.to_uint32(expiry)]
    for name,src,fn,params in [('over_cap',operator,'propose',args),('revoked_cannot_approve',reviewer,'approve',pid),('invalid_expiry',operator,'propose',[*args[:2],scval.to_int128(1),scval.to_uint32(expiry-1001)])]:
        s=simulate(src,fn,params,AuthMode.RECORD)
        assert s.error and 'Auth' not in s.error, (name,s.error)
        out['policy_checks'][name]={'passed':True,'error':s.error,'mode':'recording simulation to reach policy condition; no submission'}
    if 'agent_bundle' in proof:
        from review_bridge import verify_chain
        out['agent_commitment_verified']=verify_chain(proof['agent_bundle'],out)
    out['scope']='Public readback and recording simulations only. Actual authorization rejection is separately tested with enforcing simulation; duplicate approval tested natively.'
    return out
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    print(json.dumps(verify(json.loads(Path(sys.argv[1]).read_text())),indent=2))
