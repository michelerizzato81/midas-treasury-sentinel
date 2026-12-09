#!/usr/bin/env python3
"""Private bounded mission journal; replayable evidence and cross-session state.

A local hash chain detects inconsistent contents, not a fully rewritten or
rolled-back store. Optional separately retained head detects rollback to a
different head. No provider, wallet, signing or external action in this module.
"""
import argparse
from contextlib import contextmanager
from copy import deepcopy
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import tempfile
import evidence_gate as gate
import mission_review as mission
import portfolio as p

ROOT=Path(__file__).resolve().parent
VERSION="midas.treasury.memory.v1"
MAX_ENTRIES=256
MAX_EVENT=256_000
MAX_RESULT=512_000
MAX_DB=256*1024*1024

def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False)

def digest(x):
    return hashlib.sha256(canonical(x).encode("ascii")).hexdigest()

def clock_value(x):
    if type(x) is not int or not 1<=x<=2**53-1:
        raise ValueError("Invalid receipt clock")
    return x

def code_identity():
    # Version migrations must be deliberate. No silent replay under changed code.
    files=("mission_memory.py","mission_review.py","evidence_gate.py","portfolio.py","sentinel.py","ask.py")
    return {f:hashlib.sha256((ROOT/f).read_bytes()).hexdigest() for f in files}

def metadata(config,mode):
    if mode not in ("synthetic","live"):raise ValueError("Invalid scope mode")
    return {"schema":VERSION,"scope":p.identity(config),"mode":mode,"engine":code_identity()}

def private_parent(path):
    if path.parent.is_symlink():raise ValueError("Private non-symlink parent required")
    s=path.parent.stat()
    if not stat.S_ISDIR(s.st_mode) or s.st_uid!=os.getuid() or s.st_mode&0o077:
        raise ValueError("Use operator-owned private directory (0700)")

def file_check(s):
    if not stat.S_ISREG(s.st_mode) or s.st_uid!=os.getuid() or s.st_mode&0o077 or s.st_nlink!=1 or s.st_size>MAX_DB:
        raise ValueError("Private bounded regular database required")

def encode_event(observation,received_at,stop):
    if type(stop) is not bool:raise ValueError("Invalid stop flag")
    clock_value(received_at)
    if observation is not None and not isinstance(observation,dict):
        raise ValueError("Normalized observation object required")
    text=canonical({"observation":observation,"received_at":received_at,"provider_stop":stop})
    if len(text)>MAX_EVENT:raise ValueError("Observation too large")
    return text

def state_hash(state,review):
    return digest({"gate":state,"mission":{"cycle":review.cycle,"open":[v for _,v in sorted(review.open.items())],
                                         "evidence_gap":review.evidence_gap}})

def apply(config,state,review,event):
    if event["observation"] is None:
        new,report=gate.unavailable(state,config)
    else:
        new,report=gate.advance(state,config,event["observation"],received_at=event["received_at"])
    result=review.review(report)
    return new,report,result

def entry_hash(seq,session,event,result,checkpoint,previous):
    return digest({"seq":seq,"session":session,"event":event,"mission":result,
                   "state_sha256":checkpoint,"previous_sha256":previous})

SCHEMA="""
CREATE TABLE meta (id INTEGER PRIMARY KEY CHECK(id=1), body TEXT NOT NULL);
CREATE TABLE journal (
 seq INTEGER PRIMARY KEY CHECK(seq>0), session INTEGER NOT NULL CHECK(session>0),
 event TEXT NOT NULL, result TEXT NOT NULL, state_sha256 TEXT NOT NULL,
 previous_sha256 TEXT NOT NULL, entry_sha256 TEXT NOT NULL UNIQUE);
"""

class Journal:
    """Exclusive cooperative local-file lease; one session per opened context.

    Each committed event is durable before returning its result. State is
    reconstructed from the log on open. Keep the directory trusted and private.
    Do not copy/replace the store while it is open or use on a shared filesystem.
    """
    @classmethod
    def create(cls,path,config,mode):
        path=Path(path).absolute();private_parent(path)
        meta=canonical(metadata(config,mode))
        fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
        os.close(fd)
        con=sqlite3.connect(path)
        try:
            con.execute("PRAGMA journal_mode=DELETE")
            con.execute("PRAGMA synchronous=FULL")
            con.executescript(SCHEMA)
            con.execute("INSERT INTO meta VALUES(1,?)",(meta,))
            con.commit()
        finally:con.close()
        return digest(json.loads(meta))

    def __init__(self,path,config,mode,*,expected_head=None):
        self.path=Path(path).absolute()
        self.config=deepcopy(config);self.mode=mode;self.expected_head=expected_head
        self.con=None;self.fd=None;self.bound=False

    def __enter__(self):
        private_parent(self.path)
        self.fd=os.open(self.path,os.O_RDWR|os.O_NOFOLLOW)
        try:
            file_check(os.fstat(self.fd))
            fcntl.flock(self.fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
            self.con=sqlite3.connect(self.path.as_uri()+"?mode=rw",uri=True,timeout=2,isolation_level=None)
            self.con.execute("PRAGMA trusted_schema=OFF")
            self.con.execute("PRAGMA synchronous=FULL")
            if self.con.execute("PRAGMA journal_mode").fetchone()!=("delete",):
                raise ValueError("Unexpected journal mode")
            self._replay()
            if self.expected_head is not None:
                if not isinstance(self.expected_head,str) or not re.fullmatch(r"[a-f0-9]{64}",self.expected_head) or self.head!=self.expected_head:
                    raise ValueError("Independently retained head mismatch")
            return self
        except BaseException:
            self.close()
            raise

    def close(self):
        if self.con is not None:
            self.con.close();self.con=None
        if self.fd is not None:
            os.close(self.fd);self.fd=None
    def __exit__(self,*args):self.close()

    def _check(self):
        if self.con is None or self.fd is None:raise ValueError("Journal is not open")
        s=os.fstat(self.fd);file_check(s)
        named=self.path.lstat();file_check(named)
        if (s.st_dev,s.st_ino)!=(named.st_dev,named.st_ino):
            raise ValueError("Journal replaced during session")

    def _replay(self):
        self._check()
        meta=metadata(self.config,self.mode)
        stored=self.con.execute("SELECT id,body FROM meta").fetchall()
        if stored!=[(1,canonical(meta))]:raise ValueError("Journal scope, mode or code mismatch")
        if self.con.execute("PRAGMA quick_check").fetchall()!=[("ok",)]:raise ValueError("Database integrity failure")
        rows=self.con.execute("SELECT seq,session,event,result,state_sha256,previous_sha256,entry_sha256 FROM journal ORDER BY seq LIMIT ?",(MAX_ENTRIES+1,)).fetchall()
        if len(rows)>MAX_ENTRIES:raise ValueError("Journal capacity exceeded")
        self.state=gate.initial(self.config,self.mode);self.review=mission.Mission()
        self.head=digest(meta);self.count=0;self.last_session=0
        self.not_before=0;self.session_count=0;self.last_stop=False
        for seq,session,ev,res,checkpoint,previous,h in rows:
            if type(seq) is not int or seq!=self.count+1 or type(session) is not int:
                raise ValueError("Noncontiguous journal")
            if session==self.last_session+1:
                self.session_count=0;self.last_stop=False
            elif session!=self.last_session or self.last_session==0:
                raise ValueError("Noncontiguous sessions")
            if self.last_stop or self.session_count>=(3 if self.mode=="live" else 8):
                raise ValueError("Session limit exceeded")
            if not isinstance(ev,str) or not isinstance(res,str) or len(ev)>MAX_EVENT or len(res)>MAX_RESULT:
                raise ValueError("Invalid journal size")
            event=json.loads(ev)
            if set(event)!={"observation","received_at","provider_stop"} or ev!=encode_event(event["observation"],event["received_at"],event["provider_stop"]):
                raise ValueError("Noncanonical event")
            if event["received_at"]<self.not_before:
                raise ValueError("Receipt/backoff regression")
            self.state,report,result=apply(self.config,self.state,self.review,event)
            check=state_hash(self.state,self.review)
            if res!=canonical(result) or checkpoint!=check or previous!=self.head or h!=entry_hash(seq,session,event,result,check,self.head):
                raise ValueError("Journal replay or hash mismatch")
            self.head=h;self.count=seq;self.last_session=session
            self.session_count+=1;self.last_stop=event["provider_stop"]
            self.not_before=event["received_at"]+report["next_seconds"]
        self.session=self.last_session+1
        self.written=0;self.stopped=False

    def begin(self,config,mode):
        self._check()
        if self.bound or p.identity(config)!=p.identity(self.config) or mode!=self.mode:
            raise ValueError("Journal is already bound or scope differs")
        self.bound=True
        return deepcopy(self.state)

    def ready(self,now):
        self._check();clock_value(now)
        if not self.bound:raise ValueError("Bind the session first")
        if self.count>=MAX_ENTRIES or self.stopped or self.written>=(3 if self.mode=="live" else 8):
            return False
        return now>=self.not_before

    def record(self,observation,received_at,*,provider_stop=False):
        if not self.ready(received_at):raise ValueError("Journal capacity, session or backoff limit")
        ev=encode_event(observation,received_at,provider_stop);event=json.loads(ev)
        candidate=deepcopy(self.review)
        state,report,result=apply(self.config,deepcopy(self.state),candidate,event)
        res=canonical(result)
        if len(res)>MAX_RESULT:raise ValueError("Mission report too large")
        seq=self.count+1;checkpoint=state_hash(state,candidate)
        h=entry_hash(seq,self.session,event,result,checkpoint,self.head)
        self.con.execute("BEGIN IMMEDIATE")
        try:
            tip=self.con.execute("SELECT seq,entry_sha256 FROM journal ORDER BY seq DESC LIMIT 1").fetchone()
            expected=(self.count,self.head) if self.count else None
            if tip!=expected:raise ValueError("Journal tip changed")
            self.con.execute("INSERT INTO journal VALUES(?,?,?,?,?,?,?)",
                             (seq,self.session,ev,res,checkpoint,self.head,h))
            self.con.execute("COMMIT")
        except BaseException:
            if self.con.in_transaction:self.con.execute("ROLLBACK")
            raise
        self.state=state;self.review=candidate;self.head=h;self.count=seq
        self.last_session=self.session;self.written+=1;self.stopped=provider_stop
        self.not_before=received_at+report["next_seconds"]
        return deepcopy(state),report,{**result,"journal":{"sequence":seq,"session":self.session,
                 "entry_sha256":h,"next_eligible_receipt_at":self.not_before}}

    def summary(self):
        self._check()
        return {"mode":self.mode,"entries":self.count,"sessions_with_entries":self.last_session,
                "head_sha256":self.head,"next_eligible_receipt_at":self.not_before,
                "open_incidents":len(self.review.open),"evidence_gap_open":self.review.evidence_gap,
                "maximum_entries":MAX_ENTRIES,"replay_verified_on_open":True}

def live_config():
    raw=json.loads((ROOT/"portfolio.example.json").read_text())
    raw["policy"].update(normal_seconds=60,rapid_seconds=30,max_backoff_seconds=120)
    return p.cfg(raw)

def demo():
    """Three separate sessions, with an explicit too-early restart check."""
    import guarded_trace as g
    config=p.demo_config()
    low=lambda slot:p.fixture(config,slot,sol="90",usdc="9000",solprice="90",msolprice="112")
    partial=low(103);partial["prices"][p.USDC]=None
    batches=[[p.fixture(config),low(101)],[low(102),partial],[low(102),low(104),p.fixture(config,105)]]
    rows=[];sessions=[];wall=[1000];elapsed=[0];head=None
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/"mission.sqlite"
        genesis=Journal.create(path,config,"synthetic")
        head=genesis
        for i,batch in enumerate(batches):
            with Journal(path,config,"synthetic",expected_head=head) as j:
                # The exact prior head was retained by this demo across reopen.
                resumed=j.summary()
                if i==1:
                    early_calls=[]
                    wall[0]=j.not_before-1
                    early=g.run_cycles(config,lambda s:early_calls.append(s),1,mode="synthetic",
                                       clock=lambda:wall[0],memory=j)
                    assert early["stop_reason"]=="persistent_backoff_or_capacity" and not early_calls
                else:early=None
            with Journal(path,config,"synthetic",expected_head=head) as j:
                wall[0]=max(wall[0],j.not_before)
                seq=iter(batch);elapsed[0]=0
                def source(minimum):
                    x=deepcopy(next(seq));x["observed_at"]=x["balance_at"]=wall[0]
                    for q in x["prices"].values():
                        if q is not None:q["at"]=wall[0]-10
                    return x,False
                def wait(n):wall[0]+=n;elapsed[0]+=n
                r=g.run_cycles(config,source,len(batch),mode="synthetic",clock=lambda:wall[0],
                               wait=wait,monotonic=lambda:elapsed[0],max_seconds=10000,memory=j)
                rows.extend(r["observations"]);head=j.head
                sessions.append({"session":i+1,"resumed_entries":resumed["entries"],
                                 "early_restart_blocked":early is not None,"completed":r["cycles_completed"],
                                 "head_sha256":head})
        with Journal(path,config,"synthetic",expected_head=head) as j:verified=j.summary()
    return {"mode":"synthetic","genesis_sha256":genesis,"sessions":sessions,
            "timeline":[{"sequence":r["mission"]["journal"]["sequence"],
                         "session":r["mission"]["journal"]["session"],
                         "core_decision":r["decision"],"disposition":r["mission"]["disposition"],
                         "gate_status":r["gate_status"],"gate_category":r["gate_category"],
                         "runway_goal":r["mission"]["runway_goal"],
                         "transitions":r["mission"]["incident_transitions"],
                         "open_incidents":r["mission"]["open_incidents"],
                         "entry_sha256":r["mission"]["journal"]["entry_sha256"]} for r in rows],
            "final":verified,"scope":"Synthetic only; local journal replay, no new provider access. Hash chain is not an external attestation."}

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    modes=parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--demo",action="store_true")
    modes.add_argument("--init-live",action="store_true")
    modes.add_argument("--verify-live",action="store_true")
    parser.add_argument("--memory",type=Path)
    parser.add_argument("--expected-head")
    args=parser.parse_args()
    if args.demo:
        if args.memory or args.expected_head:parser.error("Demo uses temporary synthetic storage")
        result=demo()
    else:
        if not args.memory:parser.error("Specify a private journal path")
        config=live_config()
        if args.init_live:
            if args.expected_head:parser.error("Expected head is only for verification")
            result={"created":True,"mode":"live","head_sha256":Journal.create(args.memory,config,"live")}
        else:
            with Journal(args.memory,config,"live",expected_head=args.expected_head) as j:result=j.summary()
    print(json.dumps(result,indent=2,sort_keys=True,allow_nan=False))
