import unittest
from sentinel import *
class Test(unittest.TestCase):
    def setUp(self):
        self.inv=[{'memo':'A','amount':'10.00','asset':'USDC:issuer'}]
        self.p=dict(id='1',type='payment',transaction_successful=True,to='dest',memo='A',memo_type='text',amount='10.0000000',asset_type='credit_alphanum4',asset_code='USDC',asset_issuer='issuer')
    def run_case(self,p=None,complete=True): return reconcile(self.inv,[self.p] if p is None else p,'dest',source_complete=complete)['invoices'][0]['status']
    def test_exact(self): self.assertEqual(self.run_case(),'MATCHED')
    def test_duplicate_replay(self): self.assertEqual(self.run_case([self.p,self.p]),'MATCHED')
    def test_conflict(self): self.assertEqual(self.run_case([self.p,{**self.p,'amount':'9'}]),'UNKNOWN')
    def test_two_payments(self): self.assertEqual(self.run_case([self.p,{**self.p,'id':'2'}]),'REVIEW')
    def test_wrong_issuer(self): self.assertEqual(self.run_case([{**self.p,'asset_issuer':'fake'}]),'REVIEW')
    def test_wrong_amount(self): self.assertEqual(self.run_case([{**self.p,'amount':'9'}]),'REVIEW')
    def test_wrong_destination(self): self.assertEqual(self.run_case([{**self.p,'to':'other'}]),'OPEN')
    def test_failed(self): self.assertEqual(self.run_case([{**self.p,'transaction_successful':False}]),'OPEN')
    def test_wrong_memo_type(self): self.assertEqual(self.run_case([{**self.p,'memo_type':'id'}]),'OPEN')
    def test_incomplete(self): self.assertEqual(self.run_case(complete=False),'UNKNOWN')
    def test_no_payment(self): self.assertEqual(self.run_case([]),'OPEN')
    def test_duplicate_invoice(self):
        with self.assertRaises(ValueError): reconcile(self.inv*2,[],'dest')
    def test_exact_decimal(self): self.assertEqual(amount('0.0000001'),Decimal('0.0000001'))
    def test_invalid_amount(self):
        for x in ('NaN','-1','1e2','0','1.00000001','922337203685.4775808'):
            with self.subTest(x=x),self.assertRaises(ValueError): amount(x)
    def test_invalid_account(self): self.assertFalse(address_ok('G'+'A'*55))
    def test_demo(self): self.assertEqual([x['status'] for x in demo()['invoices']],['MATCHED','REVIEW','REVIEW','OPEN'])
    def test_native(self): self.assertEqual(asset({'asset_type':'native'}),'XLM')
    def test_horizon_mock(self):
        raw=bytes([48])+bytes(32); acct=base64.b32encode(raw+binascii.crc_hqx(raw,0).to_bytes(2,'little')).decode()
        h='a'*64
        def getter(url):
            if '/transactions/' in url: return {'hash':h,'successful':True,'memo_type':'text','memo':'A'}
            return {'_embedded':{'records':[{**self.p,'to':acct,'transaction_hash':h}]}}
        p,complete=fetch_testnet(acct,getter=getter)
        self.assertTrue(complete); self.assertEqual(p[0]['memo'],'A')
if __name__=='__main__': unittest.main()
