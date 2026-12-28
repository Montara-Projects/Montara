"""Local experimental render admission. No production wiring."""
import sqlite3
import time
import uuid
from pathlib import Path
from urano.commercial_catalog import PLANS, within_production_quota

POLICY = {"pro": (0,0), "developer": (0,0), "plus": (1,10), "starter": (2,25), "free": (3,60)}

class PilotQueue:
    def __init__(self, path, clock=time.time):
        self.path=Path(path); self.clock=clock
        with self.db() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS jobs(
                id TEXT PRIMARY KEY, owner TEXT NOT NULL, plan TEXT NOT NULL, kind TEXT NOT NULL,
                target TEXT NOT NULL, amount INTEGER NOT NULL, created REAL NOT NULL, eligible REAL NOT NULL,
                rank INTEGER NOT NULL, state TEXT NOT NULL, used INTEGER NOT NULL DEFAULT 0)""")
    def db(self):
        db=sqlite3.connect(self.path,timeout=15)
        db.row_factory=sqlite3.Row
        return db
    def submit(self,owner,plan,kind,target,amount=1):
        if plan not in POLICY or kind not in ("push","stage") or type(amount) is not int or not 1<=amount<=4:
            raise ValueError("Invalid production")
        now=self.clock()
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT 1 FROM jobs WHERE owner=? AND state IN ('queued','running')",(owner,)).fetchone():
                raise ValueError("Your previous render is still active.")
            counts={r[0]:r[1] for r in db.execute("SELECT kind,SUM(used) FROM jobs WHERE owner=? AND state='done' GROUP BY kind",(owner,))}
            for index in range(amount):
                if not within_production_quota(plan,kind,push_used=counts.get("push",0)+(index if kind=="push" else 0),
                                               stage_used=counts.get("stage",0)+(index if kind=="stage" else 0)):
                    raise ValueError("Production allowance reached.")
            job=uuid.uuid4().hex; rank,delay=POLICY[plan]
            db.execute("INSERT INTO jobs VALUES(?,?,?,?,?,?,?,?,?,'queued',0)",
                       (job,owner,plan,kind,target,amount,now,now+delay,rank))
        return job
    def claim(self,job):
        now=self.clock()
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            row=db.execute("SELECT state FROM jobs WHERE id=?",(job,)).fetchone()
            if not row or row["state"]!="queued":return False
            if db.execute("SELECT 1 FROM jobs WHERE state='running'").fetchone():return False
            pending=db.execute("SELECT * FROM jobs WHERE state='queued' AND eligible<=?",(now,)).fetchall()
            if not pending:return False
            selected=min(pending,key=lambda r:(max(0,r["rank"]-int((now-r["created"])//300)),r["created"],r["id"]))
            if selected["id"]!=job:return False
            db.execute("UPDATE jobs SET state='running' WHERE id=?",(job,))
            return True
    def state(self,job):
        with self.db() as db:
            row=db.execute("SELECT state FROM jobs WHERE id=?",(job,)).fetchone()
            return row[0] if row else "missing"
    def finish(self,job,used):
        with self.db() as db:
            db.execute("UPDATE jobs SET state=?,used=MIN(amount,?) WHERE id=? AND state='running'",
                       ("done" if used>0 else "failed",max(0,used),job))
    def cancel(self,owner):
        with self.db() as db:
            return bool(db.execute("UPDATE jobs SET state='cancelled' WHERE owner=? AND state='queued'",(owner,)).rowcount)
    def snapshot(self,owner):
        now=self.clock()
        with self.db() as db:
            r=db.execute("SELECT * FROM jobs WHERE owner=? ORDER BY created DESC LIMIT 1",(owner,)).fetchone()
            used={x[0]:x[1] for x in db.execute("SELECT kind,SUM(used) FROM jobs WHERE owner=? AND state='done' GROUP BY kind",(owner,))}
            queued=db.execute("SELECT COUNT(*) FROM jobs WHERE state='queued'").fetchone()[0]
            running=db.execute("SELECT COUNT(*) FROM jobs WHERE state='running'").fetchone()[0]
        return dict(state=r["state"] if r else "idle",minimum_remaining=max(0,int(r["eligible"]-now+0.999)) if r and r["state"]=="queued" else 0,
                    queued=queued,running=running,counts=used,kind=r["kind"] if r else None)
