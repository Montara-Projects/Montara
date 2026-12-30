"""Durable commercial render admission, separate from a worker's lifecycle.

Only trusted gateway/broker code may submit/claim/settle. The account plan and
billing cycle must come from a verified entitlement provider, not JSON.
A running render is never released merely because its HTTP connection closed.
"""
import sqlite3,time,uuid
from contextlib import contextmanager
from urano.commercial_catalog import PLANS,within_production_quota
from urano.commercial_owner_ledger import identity,QuotaError
from urano.commercial_pilot_queue import POLICY

class RenderQueue:
    def __init__(self,path,*,entitlement,clock=time.time,slots=1):
        if type(slots) is not int or not 1<=slots<=16:raise ValueError("Invalid slot count")
        self.path=path;self.entitlement=entitlement;self.clock=clock;self.slots=slots
        with self.tx() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS render_jobs(
              id TEXT PRIMARY KEY, owner TEXT NOT NULL, plan TEXT NOT NULL, cycle TEXT NOT NULL,
              kind TEXT NOT NULL, target TEXT NOT NULL, amount INTEGER NOT NULL, created REAL NOT NULL,
              eligible REAL NOT NULL, rank INTEGER NOT NULL, state TEXT NOT NULL, used INTEGER NOT NULL DEFAULT 0,
              UNIQUE(owner,cycle,kind,target))""")
    @contextmanager
    def tx(self):
        db=sqlite3.connect(self.path,isolation_level=None,timeout=20);db.row_factory=sqlite3.Row
        try:
            db.execute("BEGIN IMMEDIATE");yield db;db.commit()
        except BaseException:db.rollback();raise
        finally:db.close()
    def _entitlement(self,owner):
        plan,cycle=self.entitlement(owner)
        if plan not in PLANS:raise QuotaError("Commercial plan unavailable")
        if plan=='free':cycle='trial'
        elif not isinstance(cycle,str) or not 1<=len(cycle)<=128 or cycle=='trial':
            raise QuotaError("Verified billing cycle unavailable")
        return plan,cycle
    def submit(self,owner,kind,target,amount=1):
        owner=identity(owner)
        if kind not in ('push','stage') or not isinstance(target,str) or not 1<=len(target)<=512 or type(amount) is not int or not 1<=amount<=4 or kind=='stage' and amount!=1:
            raise ValueError("Invalid render reservation")
        plan,cycle=self._entitlement(owner);now=self.clock()
        with self.tx() as db:
            old=db.execute("SELECT id,state,amount FROM render_jobs WHERE owner=? AND cycle=? AND kind=? AND target=?",(owner,cycle,kind,target)).fetchone()
            if old and old['state'] in ('queued','running','done'):
                if old['amount']!=amount:raise QuotaError("Render identity changed")
                return old['id']
            if db.execute("SELECT 1 FROM render_jobs WHERE owner=? AND state IN ('queued','running')",(owner,)).fetchone():
                raise QuotaError("Previous render is still active")
            counts={r[0]:r[1] for r in db.execute("""SELECT kind,SUM(CASE WHEN state='done' THEN used ELSE amount END)
                FROM render_jobs WHERE owner=? AND cycle=? AND state IN ('queued','running','done') GROUP BY kind""",(owner,cycle))}
            for i in range(amount):
                if not within_production_quota(plan,kind,push_used=counts.get('push',0)+(i if kind=='push' else 0),stage_used=counts.get('stage',0)+(i if kind=='stage' else 0)):
                    raise QuotaError("Production allowance reached")
            # Retry failed/cancelled render as a fresh admission, preserve its
            # previous id and move old unique target to an audit-only namespace.
            if old:db.execute("UPDATE render_jobs SET target=? WHERE id=?",('terminal:'+old['id'],old['id']))
            job=str(uuid.uuid4());rank,delay=POLICY[plan]
            db.execute("INSERT INTO render_jobs VALUES(?,?,?,?,?,?,?,?,?,?, 'queued',0)",(job,owner,plan,cycle,kind,target,amount,now,now+delay,rank))
            return job
    def claim(self,owner,job):
        owner,job=identity(owner),identity(job);now=self.clock()
        plan,cycle=self._entitlement(owner)
        with self.tx() as db:
            row=db.execute("SELECT * FROM render_jobs WHERE id=? AND owner=?",(job,owner)).fetchone()
            if not row or row['state']!='queued':return False
            if (row['plan'],row['cycle'])!=(plan,cycle):
                db.execute("UPDATE render_jobs SET state='cancelled' WHERE id=?",(job,));return False
            if db.execute("SELECT COUNT(*) FROM render_jobs WHERE state='running'").fetchone()[0]>=self.slots:return False
            pending=db.execute("SELECT * FROM render_jobs WHERE state='queued' AND eligible<=?",(now,)).fetchall()
            if not pending:return False
            first=min(pending,key=lambda r:(max(0,r['rank']-int((now-r['created'])//300)),r['created'],r['id']))
            if first['id']!=job:return False
            db.execute("UPDATE render_jobs SET state='running' WHERE id=?",(job,));return True
    def finish(self,owner,job,used):
        owner,job=identity(owner),identity(job)
        with self.tx() as db:
            row=db.execute("SELECT amount,state,used FROM render_jobs WHERE owner=? AND id=?",(owner,job)).fetchone()
            if not row or type(used) is not int or not 0<=used<=row['amount']:raise QuotaError("Invalid verified settlement")
            desired='done' if used else 'failed'
            if row['state']==desired and row['used']==used:return
            if row['state']!='running':raise QuotaError("Render not running")
            db.execute("UPDATE render_jobs SET state=?,used=? WHERE id=?",(desired,used,job))
    def cancel(self,owner,job):
        owner,job=identity(owner),identity(job)
        with self.tx() as db:return bool(db.execute("UPDATE render_jobs SET state='cancelled' WHERE owner=? AND id=? AND state='queued'",(owner,job)).rowcount)
    def snapshot(self,owner):
        owner=identity(owner);plan,cycle=self._entitlement(owner);now=self.clock()
        with self.tx() as db:
            latest=db.execute("SELECT id,kind,state,eligible FROM render_jobs WHERE owner=? ORDER BY created DESC,rowid DESC LIMIT 1",(owner,)).fetchone()
            counts={r[0]:r[1] for r in db.execute("SELECT kind,SUM(used) FROM render_jobs WHERE owner=? AND cycle=? AND state='done' GROUP BY kind",(owner,cycle))}
            queued=db.execute("SELECT COUNT(*) FROM render_jobs WHERE state='queued'").fetchone()[0]
            running=db.execute("SELECT COUNT(*) FROM render_jobs WHERE state='running'").fetchone()[0]
            return dict(state=latest['state'] if latest else 'idle',minimum_remaining=max(0,int(latest['eligible']-now+.999)) if latest and latest['state']=='queued' else 0,queued=queued,running=running,counts=counts,kind=latest['kind'] if latest else None)
