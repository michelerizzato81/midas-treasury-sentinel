"""Private, read-only demonstration server: only index, health, fixed transaction."""
import argparse, datetime as dt, json, threading, time, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from monitor import snapshot
from portfolio import snapshot as portfolio_snapshot
ROOT=Path(__file__).resolve().parent
proof=json.loads((ROOT/'CONTROLLED_TESTNET.json').read_text())
lock=threading.Lock()
latest=(0,None)
def check():
    global latest
    with lock:
        if latest[1] and time.monotonic()-latest[0]<60:return latest[1]
        now=dt.datetime.now(dt.timezone.utc).isoformat()
        try:
            url='https://horizon-testnet.stellar.org/transactions/'+proof['transaction_hash']
            with urllib.request.urlopen(url,timeout=10) as r:d=json.load(r)
            valid=d['hash']==proof['transaction_hash'] and d['successful'] is True and d['ledger']==proof['ledger'] and d['memo_type']=='text' and d['memo']==proof['invoice']['memo']
            result={'verified':valid,'ledger':d['ledger'] if valid else None,'checked_at':now,'scope':'transaction status and memo only; full payment reconciliation captured separately'}
        except Exception:
            result={'verified':False,'ledger':None,'checked_at':now,'scope':'network unavailable or incompatible response'}
        latest=(time.monotonic(),result)
        return result
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path=='/':
            data=(ROOT/'index.html').read_bytes();kind='text/html; charset=utf-8'
        elif self.path=='/jury':
            data=(ROOT/'jury.html').read_bytes();kind='text/html; charset=utf-8'
        elif self.path=='/wallet':
            data=(ROOT/'wallet.html').read_bytes();kind='text/html; charset=utf-8'
        elif self.path=='/benchmark':
            data=(ROOT/'benchmark.html').read_bytes();kind='text/html; charset=utf-8'
        elif self.path=='/health':
            data=b'{"status":"ok","version":"0.9","mode":"read-only testnet demo"}';kind='application/json'
        elif self.path=='/api/payment':
            data=json.dumps(check()).encode();kind='application/json'
        elif self.path=='/api/monitor':
            data=json.dumps(snapshot()).encode();kind='application/json'
        elif self.path=='/api/portfolio':
            data=json.dumps(portfolio_snapshot()).encode();kind='application/json'
        else:
            self.send_error(404);return
        self.send_response(200);self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'");self.end_headers();self.wfile.write(data)
def main():
    import ipaddress
    p=argparse.ArgumentParser();p.add_argument('--bind',default='127.0.0.1');p.add_argument('--port',type=int,default=18765);a=p.parse_args()
    address=ipaddress.ip_address(a.bind)
    if address.version!=4 or not (address.is_loopback or address in ipaddress.ip_network('100.64.0.0/10')):p.error('only loopback or Tailscale-range IPv4 binding permitted')
    ThreadingHTTPServer((a.bind,a.port),Handler).serve_forever()
if __name__=='__main__':main()
