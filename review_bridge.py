"""Deterministic, unsigned evidence package; synthetic-to-Testnet demo only.
No private key handling, transaction sending, or approval decisions.
"""
import json, re
from decimal import Decimal
from agent import SentinelAgent, digest
from sentinel import address_ok
from datetime import datetime, timezone

NETWORK='Test SDF Network ; September 2015'
CAP=10_000_000
POLICY={'XLM':'10'}
def sample(now=None):
    now=now or datetime.now(timezone.utc).isoformat()
    return {'mode':'SYNTHETIC','ledger':101,'observed_at':now,'complete':True,
            'balances':{'XLM':'9.5'},'reconciliation':{'source_complete':True,'invoices':[],'alerts':[]}}

def contract_ok(value):
    # Contract StrKey is a distinct address type, CRC validation via stdlib.
    import base64,binascii
    if not isinstance(value,str) or not re.fullmatch(r'C[A-Z2-7]{55}',value):return False
    try:
        raw=base64.b32decode(value)
        return len(raw)==35 and raw[0]==16 and binascii.crc_hqx(raw[:-2],0).to_bytes(2,'little')==raw[-2:]
    except (ValueError,TypeError):return False

def build_bundle(evidence,reviewed_at,contract,recipient,chain_ledger,expiry):
    if evidence.get('mode')!='SYNTHETIC':raise ValueError('only synthetic fixture is authorized')
    if not contract_ok(contract) or not address_ok(recipient):raise ValueError('invalid contract or recipient')
    if type(chain_ledger)!=int or not 0<=chain_ledger<2**32:raise ValueError('invalid chain ledger')
    if type(expiry)!=int or not chain_ledger<expiry<2**32 or expiry-chain_ledger>17280:raise ValueError('invalid expiry')
    agent=SentinelAgent(POLICY)
    report=agent.review(evidence,now=reviewed_at)
    if report['decision']!='INVESTIGATE' or report['evidence_issues']:raise ValueError('report not eligible')
    selected=[p for p in report['proposals'] if p['incident_id']=='reserve:XLM' and p['action']=='REVIEW_RESERVE_POLICY']
    if len(selected)!=1:raise ValueError('no unique reserve proposal')
    event=next(e for e in report['events'] if e['id']=='reserve:XLM')
    exact=Decimal(event['shortfall'])*10_000_000
    if exact!=exact.to_integral_value() or not 0<exact<=CAP:raise ValueError('shortfall outside attestation cap')
    body={'schema':'MIDAS_REVIEW_V1','target_network':NETWORK,'contract':contract,'recipient':recipient,
          'amount_stroops':int(exact),'chain_ledger_at_review':chain_ledger,'expiry_ledger':expiry,
          'source_mode':'SYNTHETIC','policy':dict(POLICY),'evidence':evidence,'report':report,'proposal':selected[0],
          'purpose':'REVIEW_ATTESTATION_ONLY_NO_PAYMENT'}
    # Commitment binds the entire report, explicit chain context, and proposal.
    return {'body':body,'commitment_sha256':digest(body)}

def verify_bundle(bundle):
    if set(bundle)!={'body','commitment_sha256'}:raise ValueError('invalid bundle')
    b=bundle['body']
    rebuilt=build_bundle(b['evidence'],b['report']['at'],b['contract'],b['recipient'],b['chain_ledger_at_review'],b['expiry_ledger'])
    if rebuilt!=bundle:raise ValueError('bundle mismatch; report or context modified')
    return rebuilt['commitment_sha256']

def verify_chain(bundle,onchain):
    b=bundle['body']; expected=verify_bundle(bundle)
    if (onchain.get('contract_id')!=b['contract'] or onchain.get('evidence_digest')!=expected
        or onchain.get('recipient')!=b['recipient'] or onchain.get('proposal_stroops')!=b['amount_stroops']
        or onchain.get('expires')!=b['expiry_ledger']):raise ValueError('on-chain commitment or fields mismatch')
    return True
