"""Transactional append-only decision journal; replay reconstructs the agent, not pickle."""
import json,sqlite3,os,stat
from pathlib import Path
from agent import SentinelAgent,digest
VERSION=1
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False)
class Journal:
    def __init__(self,path,policy=None,max_age_seconds=120):
        p=Path(path)
        # Keep SQLite data out of public repos; use a private parent directory.
        if not p.parent.is_dir() or p.parent.is_symlink() or os.stat(p.parent).st_mode & 0o077: raise ValueError('journal parent must be private (0700)')
        if p.is_symlink():raise ValueError('symlink refused')
        if not p.exists():
            fd=os.open(p,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd)
        st=p.stat()
        if not stat.S_ISREG(st.st_mode) or st.st_mode & 0o077 or st.st_uid!=os.getuid():raise ValueError('journal file must be owner-only')
        self.spec={'schema':VERSION,'policy':policy or {},'max_age_seconds':max_age_seconds,'engine_digest':digest(Path(__file__).with_name('agent.py').read_text())}
        self.db=sqlite3.connect(p,timeout=10,isolation_level=None)
        try:
            self.db.execute('BEGIN IMMEDIATE')
            self.db.execute('CREATE TABLE IF NOT EXISTS meta (id INTEGER PRIMARY KEY CHECK(id=1), specification TEXT NOT NULL)')
            self.db.execute('CREATE TABLE IF NOT EXISTS journal (seq INTEGER PRIMARY KEY, evidence TEXT NOT NULL, observed_now TEXT NOT NULL, report TEXT NOT NULL, previous TEXT NOT NULL, head TEXT NOT NULL)')
            row=self.db.execute('SELECT specification FROM meta WHERE id=1').fetchone()
            if row is None:self.db.execute('INSERT INTO meta VALUES (1,?)',(canon(self.spec),))
            elif json.loads(row[0])!=self.spec:raise ValueError('policy/engine changed, migration required')
            self.db.commit()
        except BaseException:self.db.rollback();self.db.close();raise
    def close(self):self.db.close()
    def _replay(self,expected_head=None):
        a=SentinelAgent(self.spec['policy'],self.spec['max_age_seconds'])
        head=digest(self.spec);count=0
        for seq,e,n,r,prev,h in self.db.execute('SELECT * FROM journal ORDER BY seq'):
            count+=1
            if seq!=count or prev!=head:raise ValueError('journal sequence/chain broken')
            data=json.loads(e);report=json.loads(r)
            calculated=a.review(data,now=n)
            if report!=calculated:raise ValueError('journal decision differs from replay')
            expected=digest({'seq':seq,'evidence':data,'now':n,'report':report,'previous':prev})
            if h!=expected:raise ValueError('journal digest mismatch')
            head=h
        if expected_head is not None and head!=expected_head:raise ValueError('external anchor mismatch')
        return a,count,head
    def verify(self,expected_head=None):
        self.db.execute('BEGIN')
        try:a,count,head=self._replay(expected_head);self.db.commit();return a,count,head
        except BaseException:self.db.rollback();raise
    def append(self,evidence,now,expected_head=None):
        self.db.execute('BEGIN IMMEDIATE')
        try:
            a,n,prev=self._replay(expected_head)
            if n>=1000:raise ValueError('journal capacity reached; reviewed migration required')
            r=a.review(evidence,now=now);seq=n+1
            head=digest({'seq':seq,'evidence':evidence,'now':now,'report':r,'previous':prev})
            self.db.execute('INSERT INTO journal VALUES (?,?,?,?,?,?)',(seq,canon(evidence),now,canon(r),prev,head))
            self.db.commit();return r,head
        except BaseException:self.db.rollback();raise
