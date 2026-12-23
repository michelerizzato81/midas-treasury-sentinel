"""Disposable local rehearsal signer. Never use with any real wallet secret."""
import json,sys
from stellar_sdk import Keypair,TransactionEnvelope
from wallet_review import NET,check_intent
if __name__=='__main__':
    data=json.load(sys.stdin);k=Keypair.from_secret(data['seed']);p=data['package'];tx=TransactionEnvelope.from_xdr(p['unsigned_xdr'],NET)
    if p['network']!=NET or p['reviewer']!=k.public_key or tx.hash_hex()!=p['transaction_hash'] or tx.signatures:raise ValueError('unexpected rehearsal input')
    check_intent(tx,data['bundle'],k.public_key)
    tx.sign(k);print(tx.to_xdr())
