"""C4 staging: authenticated owner entitlements and atomic storage reservations.

An explicit trusted operator or verified billing adapter assigns a plan to an
Owner UUID. Callers must supply a server-authoritative inventory of physical
R2/local retained bytes before accepting uploads. No browser input is trusted
for identity, inventory or plan. This module is not yet installed in the gateway.
"""
from contextlib import contextmanager
import sqlite3
import time
import uuid
from pathlib import Path
from urano.commercial_catalog import PLANS, within_cloud_upload

class QuotaError(ValueError): pass

def identity(value):
    if not isinstance(value,str) or str(uuid.UUID(value)) != value:
        raise ValueError("Canonical UUID required")
    return value

def byte_count(value):
    if type(value) is not int or not 0 <= value <= 2**60:
        raise ValueError("Invalid byte count")
    return value

class OwnerLedger:
    def __init__(self,path, *, clock=time.time, inventory_max_age=300):
        self.path=Path(path);self.clock=clock;self.max_age=inventory_max_age
        with self.tx() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS entitlement(owner TEXT PRIMARY KEY, plan TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS inventory(owner TEXT PRIMARY KEY, total INTEGER NOT NULL, observed REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS project_inventory(owner TEXT NOT NULL, project TEXT NOT NULL, bytes INTEGER NOT NULL, PRIMARY KEY(owner,project));
            CREATE TABLE IF NOT EXISTS reservation(id TEXT PRIMARY KEY, owner TEXT NOT NULL, project TEXT NOT NULL, bytes INTEGER NOT NULL, state TEXT NOT NULL CHECK(state IN ('reserved','committed','released')));
            """)
    @contextmanager
    def tx(self):
        db=sqlite3.connect(self.path,timeout=30,isolation_level=None)
        try:
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except BaseException:
            db.rollback();raise
        finally:db.close()
    def assign(self,owner,plan):
        owner=identity(owner)
        if plan not in PLANS:raise ValueError("Unknown plan")
        with self.tx() as db:
            db.execute("INSERT INTO entitlement VALUES (?,?) ON CONFLICT(owner) DO UPDATE SET plan=excluded.plan",(owner,plan))
    def plan(self,owner):
        owner=identity(owner)
        with self.tx() as db:
            row=db.execute("SELECT plan FROM entitlement WHERE owner=?",(owner,)).fetchone()
            if not row:raise QuotaError("Account has not been assigned a commercial plan")
            return row[0]
    def optional_plan(self,owner):
        owner=identity(owner)
        with self.tx() as db:
            row=db.execute("SELECT plan FROM entitlement WHERE owner=?",(owner,)).fetchone()
            return row[0] if row else None
    def reconcile(self,owner,total,projects):
        """Trusted reconciler only. Must enumerate retained cold versions and
        local-only physical objects without double-counting mirrors. Refuse
        reconciliation until no reservations/commits are awaiting settlement;
        the caller must atomically quiesce uploads at the broker."""
        owner=identity(owner);total=byte_count(total)
        if not isinstance(projects,dict):raise ValueError("Invalid project inventory")
        rows=[(owner,identity(p),byte_count(n)) for p,n in projects.items()]
        if sum(row[2] for row in rows)>total:raise ValueError("Project inventory exceeds total")
        with self.tx() as db:
            if db.execute("SELECT 1 FROM reservation WHERE owner=? AND state='reserved'",(owner,)).fetchone():
                raise QuotaError("Pending reservations require settlement before reconciliation")
            db.execute("INSERT INTO inventory VALUES (?,?,?) ON CONFLICT(owner) DO UPDATE SET total=excluded.total, observed=excluded.observed",(owner,total,self.clock()))
            db.execute("DELETE FROM project_inventory WHERE owner=?",(owner,))
            db.executemany("INSERT INTO project_inventory VALUES (?,?,?)",rows)
    def reserve(self,owner,project,upload,size):
        owner,project,upload=map(identity,(owner,project,upload));size=byte_count(size)
        with self.tx() as db:
            row=db.execute("SELECT owner,project,bytes,state FROM reservation WHERE id=?",(upload,)).fetchone()
            if row:
                if row!=(owner,project,size,'reserved'):raise QuotaError("Reservation identity or state mismatch")
                return upload
            plan=db.execute("SELECT plan FROM entitlement WHERE owner=?",(owner,)).fetchone()
            inv=db.execute("SELECT total,observed FROM inventory WHERE owner=?",(owner,)).fetchone()
            if not plan or not inv or not 0<=self.clock()-inv[1]<=self.max_age:raise QuotaError("Verified quota inventory unavailable")
            project_row=db.execute("SELECT bytes FROM project_inventory WHERE owner=? AND project=?",(owner,project)).fetchone()
            pending=db.execute("SELECT COALESCE(SUM(bytes),0),COALESCE(SUM(CASE WHEN project=? THEN bytes ELSE 0 END),0) FROM reservation WHERE owner=? AND state='reserved'",(project,owner)).fetchone()
            if not within_cloud_upload(plan[0],file_bytes=size,project_bytes=(project_row or (0,))[0]+pending[1],account_bytes=inv[0]+pending[0]):
                raise QuotaError("Upload exceeds plan storage limits")
            db.execute("INSERT INTO reservation VALUES (?,?,?,?,'reserved')",(upload,owner,project,size))
            return upload
    def settle(self,owner,upload,*,stored):
        """Trusted storage completion only. For partial uploads, confirm physical
        deletion before release; never let a failed upload silently free quota."""
        owner,upload=map(identity,(owner,upload))
        if type(stored) is not bool:raise ValueError("Verified settlement required")
        desired='committed' if stored else 'released'
        with self.tx() as db:
            row=db.execute("SELECT project,bytes,state FROM reservation WHERE owner=? AND id=?",(owner,upload)).fetchone()
            if not row:raise QuotaError("Unknown reservation")
            project,size,state=row
            if state==desired:return
            if state!='reserved':raise QuotaError("Reservation already settled")
            if stored:
                assert db.execute("UPDATE inventory SET total=total+? WHERE owner=?",(size,owner)).rowcount==1
                db.execute("INSERT INTO project_inventory VALUES (?,?,?) ON CONFLICT(owner,project) DO UPDATE SET bytes=bytes+excluded.bytes",(owner,project,size))
            db.execute("UPDATE reservation SET state=? WHERE id=?",(desired,upload))
