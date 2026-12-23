"""External wallet preparation and signature verification, Testnet only. Never submits."""
import argparse,json,time
from pathlib import Path
from stellar_sdk import Address,Keypair,Network,SorobanServer,TransactionBuilder,TransactionEnvelope,scval,xdr
from stellar_sdk.soroban_rpc import AuthMode
from review_bridge import verify_bundle,verify_chain
NET=Network.TESTNET_NETWORK_PASSPHRASE
WASM='ab5769e8b6fdc28587ec281815407968ca93ffae9102709f4e05af4da89bc3ab'
WALLET_REGISTRY_WASM='c276c7614d47e8e91d349d9326fa74498121caa601b2a6872a40973ee3ef0388'
MAX_FEE=1_000_000  # 0.1 faucet XLM
RPC='https://soroban-testnet.stellar.org'
SOURCE_AUTH=xdr.SorobanCredentialsType.SOROBAN_CREDENTIALS_SOURCE_ACCOUNT

def inspect_registry(rpc,bundle,reviewer):
    verify_bundle(bundle);b=bundle['body']
    if rpc.get_network().passphrase!=NET:raise ValueError('wrong network')
    key=xdr.LedgerKey(xdr.LedgerEntryType.CONTRACT_DATA,contract_data=xdr.LedgerKeyContractData(Address(b['contract']).to_xdr_sc_address(),xdr.SCVal(xdr.SCValType.SCV_LEDGER_KEY_CONTRACT_INSTANCE),xdr.ContractDataDurability.PERSISTENT))
    res=rpc.get_ledger_entries([key])
    if not res.entries or len(res.entries)!=1:raise ValueError('registry unavailable')
    inst=xdr.LedgerEntryData.from_xdr(res.entries[0].xdr).contract_data.val.instance
    if not inst or not inst.executable.wasm_hash or inst.executable.wasm_hash.hash.hex() not in (WASM,WALLET_REGISTRY_WASM):raise ValueError('unrecognized registry Wasm')
    fields={tuple(scval.to_native(e.key)):scval.to_native(e.val) for e in inst.storage.sc_map}
    if fields[('Reviewer',)].address!=reviewer or fields[('Operator',)].address==reviewer:raise ValueError('not the separate registered reviewer')
    p=fields[('Proposal',0)]
    verify_chain(bundle,{'contract_id':b['contract'],'recipient':p['recipient'].address,'proposal_stroops':p['stroops'],'expires':p['expires'],'evidence_digest':p['evidence'].hex()})
    return {'state':p['state'][0],'ledger':res.latest_ledger,'wasm_sha256':inst.executable.wasm_hash.hash.hex(),'reviewer':reviewer,'contract':b['contract'],'expiry':p['expires']}

def check_intent(tx,bundle,reviewer,now=None):
    verify_bundle(bundle);b=bundle['body'];t=tx.transaction
    if t.source.account_id!=reviewer or t.source.account_muxed_id is not None or len(t.operations)!=1 or t.fee>MAX_FEE or t.fee<=0:raise ValueError('source, fee or operation count mismatch')
    op=t.operations[0]
    if op.source is not None or not hasattr(op,'host_function') or op.host_function.type!=xdr.HostFunctionType.HOST_FUNCTION_TYPE_INVOKE_CONTRACT:raise ValueError('wrong operation')
    f=op.host_function.invoke_contract
    if Address.from_xdr_sc_address(f.contract_address).address!=b['contract'] or f.function_name.sc_symbol!=b'approve' or [scval.to_native(x) for x in f.args]!=[0]:raise ValueError('wrong contract invocation')
    if len(op.auth)!=1 or op.auth[0].credentials.type!=SOURCE_AUTH:raise ValueError('unexpected authorization')
    root=op.auth[0].root_invocation
    if root.sub_invocations or root.function.contract_fn!=f:raise ValueError('unexpected invocation tree')
    if t.memo.to_xdr_object().type!=xdr.MemoType.MEMO_NONE:raise ValueError('unexpected memo')
    if not t.preconditions or not t.preconditions.time_bounds:raise ValueError('missing expiry')
    horizon=t.preconditions.time_bounds.max_time
    now=int(time.time()) if now is None else now
    if not now<horizon<=now+300:raise ValueError('expired or excessive transaction lifetime')

def prepare(bundle,reviewer,rpc=None):
    rpc=rpc or SorobanServer(RPC)
    observed=inspect_registry(rpc,bundle,reviewer)
    if observed['state']!='Pending' or observed['ledger']>=observed['expiry']:raise ValueError('only unexpired pending proposal can be approved')
    tx=TransactionBuilder(rpc.load_account(reviewer),NET,base_fee=1000).append_invoke_contract_function_op(observed['contract'],'approve',[scval.to_uint64(0)]).set_timeout(120).build()
    sim=rpc.simulate_transaction(tx,auth_mode=AuthMode.RECORD,use_upgraded_auth=False)
    if sim.error:raise ValueError('simulation rejected')
    tx=rpc.prepare_transaction(tx,sim,use_upgraded_auth=False);check_intent(tx,bundle,reviewer)
    if tx.signatures:raise ValueError('expected unsigned')
    return {'network':NET,'reviewer':reviewer,'commitment_sha256':verify_bundle(bundle),'unsigned_xdr':tx.to_xdr(),'transaction_hash':tx.hash_hex(),'state_observed':observed,'scope':'Unsigned Testnet approval only. Sign externally. This tool does not submit.'}

def verify_signed(bundle,package,signed_xdr,expected_reviewer):
    if package['network']!=NET or package['reviewer']!=expected_reviewer or package['commitment_sha256']!=verify_bundle(bundle):raise ValueError('package context mismatch')
    unsigned=TransactionEnvelope.from_xdr(package['unsigned_xdr'],NET)
    signed=TransactionEnvelope.from_xdr(signed_xdr,NET)
    check_intent(unsigned,bundle,expected_reviewer);check_intent(signed,bundle,expected_reviewer)
    if unsigned.signatures or signed.hash_hex()!=unsigned.hash_hex() or signed.hash_hex()!=package['transaction_hash']:raise ValueError('transaction body modified')
    if len(signed.signatures)!=1:raise ValueError('expected one reviewer signature')
    try:Keypair.from_public_key(expected_reviewer).verify(signed.hash(),signed.signatures[0].signature)
    except Exception as exc:raise ValueError('invalid reviewer signature') from exc
    return {'signature_verified':True,'hash':signed.hash_hex(),'submitted':False,'scope':'Cryptographic verification only; not a current authorization or network confirmation.'}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('bundle_file');p.add_argument('reviewer');p.add_argument('--inspect',action='store_true');p.add_argument('--package');p.add_argument('--signed-xdr-file');a=p.parse_args()
    bundle=json.loads(Path(a.bundle_file).read_text());bundle=bundle.get('agent_bundle',bundle)
    if a.inspect:result=inspect_registry(SorobanServer(RPC),bundle,a.reviewer)
    elif a.package and a.signed_xdr_file:result=verify_signed(bundle,json.loads(Path(a.package).read_text()),Path(a.signed_xdr_file).read_text().strip(),a.reviewer)
    elif a.package or a.signed_xdr_file:p.error('provide both package and signed XDR file')
    else:result=prepare(bundle,a.reviewer)
    print(json.dumps(result,indent=2))
