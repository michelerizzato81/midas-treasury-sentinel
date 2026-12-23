import unittest, copy
from stellar_sdk import Account, Keypair, TransactionBuilder, Network, scval, xdr
from wallet_review import *
from review_bridge import build_bundle,sample
CONTRACT='CADAENBGMGZJGTNWXQVIDXKDDFBXL4T3NH5UFDITDZMFBJMOGEXY55EM'
class WalletTests(unittest.TestCase):
 def setUp(self):
  self.k=Keypair.random();e=sample();self.b=build_bundle(e,e['observed_at'],CONTRACT,self.k.public_key,100,200)
  tx=TransactionBuilder(Account(self.k.public_key,1),NET,base_fee=1000).append_invoke_contract_function_op(CONTRACT,'approve',[scval.to_uint64(0)]).set_timeout(120).build()
  f=tx.transaction.operations[0].host_function.invoke_contract
  auth=xdr.SorobanAuthorizationEntry(xdr.SorobanCredentials(SOURCE_AUTH),xdr.SorobanAuthorizedInvocation(xdr.SorobanAuthorizedFunction(xdr.SorobanAuthorizedFunctionType.SOROBAN_AUTHORIZED_FUNCTION_TYPE_CONTRACT_FN,contract_fn=f),[]))
  tx.transaction.operations[0].auth=[auth];self.tx=tx
  self.package={'network':NET,'reviewer':self.k.public_key,'commitment_sha256':verify_bundle(self.b),'unsigned_xdr':tx.to_xdr(),'transaction_hash':tx.hash_hex()}
 def test_external_signature(self):
  self.tx.sign(self.k);self.assertTrue(verify_signed(self.b,self.package,self.tx.to_xdr(),self.k.public_key)['signature_verified'])
 def test_wrong_signer(self):
  self.tx.sign(Keypair.random())
  with self.assertRaises(ValueError):verify_signed(self.b,self.package,self.tx.to_xdr(),self.k.public_key)
 def test_tampered_transaction(self):
  self.tx.transaction.fee+=1;self.tx.sign(self.k)
  with self.assertRaises(ValueError):verify_signed(self.b,self.package,self.tx.to_xdr(),self.k.public_key)
 def test_mainnet_signature(self):
  self.tx=TransactionEnvelope.from_xdr(self.tx.to_xdr(),Network.PUBLIC_NETWORK_PASSPHRASE);self.tx.sign(self.k)
  with self.assertRaises(ValueError):verify_signed(self.b,self.package,self.tx.to_xdr(),self.k.public_key)
 def test_unsigned_not_accepted(self):
  with self.assertRaises(ValueError):verify_signed(self.b,self.package,self.tx.to_xdr(),self.k.public_key)
 def test_wrong_action(self):
  self.tx.transaction.operations[0].host_function.invoke_contract.function_name.sc_symbol=b'revoke'
  with self.assertRaises(ValueError):check_intent(self.tx,self.b,self.k.public_key)
