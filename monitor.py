"""Fixed-public-receipt monitor, private SQLite and transition alerts. No signing."""
import datetime as dt, json, os, sqlite3, stat, urllib.request, urllib.error
from pathlib import Path
ROOT=Path(__file__).resolve().parent
STATE=Path.home()/'.local/state/midas-stellar/monitor.sqlite3'
ROOT_URL='https://horizon-testnet.stellar.org/transactions/'
def targets():
    p=json.loads((ROOT/'CONTROLLED_TESTNET.json').read_text())
    a=json.loads((ROOT/'AGENT_SOROBAN.json').read_text())
    return {'controlled_payment':{'hash':p['transaction_hash'],'ledger':p['ledger'],'memo':p['invoice']['memo']},
            'agent_revocation':{'hash':a['transactions']['revoke']['hash'],'ledger':a['transactions']['revoke']['ledger']}}
def fetch(url):
    with urllib.request.urlopen(url,timeout=12) as res:return json.load(res)
def observe(target,getter=fetch):
    try:
        d=getter(ROOT_URL+target['hash'])
        if d.get('hash')!=target['hash'] or d.get('ledger')!=target['ledger'] or d.get('successful') is not True:
            return 'MISMATCH','Receipt fields differ from the captured proof'
        if 'memo' in target and (d.get('memo')!=target['memo'] or d.get('memo_type')!='text'):
            return 'MISMATCH','Receipt memo differs from the captured proof'
        return 'VERIFIED','Fixed public transaction receipt agrees'
    except Exception:
        return 'UNAVAILABLE','Receipt unavailable, network failure or Testnet reset; no fraud inference'
def open_writer(path):
    path=Path(path);path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    if path.parent.is_symlink() or os.stat(path.parent).st_mode & 0o077:raise ValueError('private state directory required')
    if path.is_symlink():raise ValueError('symlink refused')
    if not path.exists():
        fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd)
    st=path.stat()
    if not stat.S_ISREG(st.st_mode) or st.st_uid!=os.getuid() or st.st_mode & 0o077:raise ValueError('private state file required')
    db=sqlite3.connect(path,timeout=10)
    db.execute('CREATE TABLE IF NOT EXISTS current (target TEXT PRIMARY KEY, status TEXT NOT NULL, detail TEXT NOT NULL, checked_at TEXT NOT NULL)')
    db.execute('CREATE TABLE IF NOT EXISTS alerts (id INTEGER PRIMARY KEY, target TEXT, previous TEXT, status TEXT, detail TEXT, checked_at TEXT)')
    return db
def run(path=STATE,getter=fetch,now=None):
    now=now or dt.datetime.now(dt.timezone.utc).isoformat()
    obs={name:observe(t,getter) for name,t in targets().items()}
    alerts=[];db=open_writer(path)
    try:
        with db:
            for name,(status,detail) in obs.items():
                previous=db.execute('SELECT status FROM current WHERE target=?',(name,)).fetchone()
                before=previous[0] if previous else None
                if before!=status and (before is not None or status!='VERIFIED'):
                    db.execute('INSERT INTO alerts(target,previous,status,detail,checked_at) VALUES (?,?,?,?,?)',(name,before,status,detail,now))
                    alerts.append({'target':name,'previous':before,'status':status,'detail':detail,'checked_at':now})
                db.execute('INSERT OR REPLACE INTO current VALUES (?,?,?,?)',(name,status,detail,now))
            # Retain most recent 1000 transitions; no unbounded history.
            db.execute('DELETE FROM alerts WHERE id NOT IN (SELECT id FROM alerts ORDER BY id DESC LIMIT 1000)')
    finally:db.close()
    return {'checked_at':now,'observations':obs,'new_alerts':alerts}
def snapshot(path=STATE):
    path=Path(path)
    if not path.is_file() or path.is_symlink():return {'status':'NOT_STARTED','current':[],'alerts':[]}
    try:
        db=sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=2);db.row_factory=sqlite3.Row
        try:
            rows=[dict(x) for x in db.execute('SELECT * FROM current ORDER BY target')]
            alerts=[dict(x) for x in db.execute('SELECT target,previous,status,detail,checked_at FROM alerts ORDER BY id DESC LIMIT 20')]
        finally:db.close()
        now=dt.datetime.now(dt.timezone.utc)
        fresh=bool(rows) and all(0<=(now-dt.datetime.fromisoformat(x['checked_at'])).total_seconds()<=900 for x in rows)
        return {'status':'FRESH' if fresh else 'STALE','current':rows,'alerts':alerts,'scope':'Fixed receipt status and memo only; not live treasury balances or contract state.'}
    except Exception:return {'status':'UNAVAILABLE','current':[],'alerts':[]}
if __name__=='__main__':print(json.dumps(run(),indent=2))
