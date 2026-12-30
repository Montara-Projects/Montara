import tempfile, unittest, uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urano.commercial_owner_ledger import OwnerLedger,QuotaError
from urano.commercial_catalog import MB,GB

def uid():return str(uuid.uuid4())

class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.now=1000;self.ledger=OwnerLedger(Path(self.temp.name)/'ledger.sqlite',clock=lambda:self.now)
        self.owner,self.project=uid(),uid()
    def setup_owner(self,*,total=0,project=0):
        self.ledger.assign(self.owner,'free')
        self.ledger.reconcile(self.owner,total,{self.project:project})
    def test_unassigned_and_stale(self):
        with self.assertRaises(QuotaError):self.ledger.reserve(self.owner,self.project,uid(),1)
        self.setup_owner();self.now+=301
        with self.assertRaises(QuotaError):self.ledger.reserve(self.owner,self.project,uid(),1)
    def test_concurrent_account_limit(self):
        self.setup_owner(total=2*GB-200*MB)
        def attempt(_):
            try:self.ledger.reserve(self.owner,uid(),uid(),150*MB);return True
            except QuotaError:return False
        with ThreadPoolExecutor(max_workers=8) as pool: self.assertEqual(sum(pool.map(attempt,range(8))),1)
    def test_project_and_file_limits(self):
        self.setup_owner(total=900*MB,project=900*MB)
        for n in (101*MB,251*MB):
            with self.assertRaises(QuotaError):self.ledger.reserve(self.owner,self.project,uid(),n)
    def test_idempotent_and_cross_owner(self):
        self.setup_owner();u=uid()
        self.assertEqual(self.ledger.reserve(self.owner,self.project,u,100*MB),u)
        self.assertEqual(self.ledger.reserve(self.owner,self.project,u,100*MB),u)
        other=uid()
        with self.assertRaises(QuotaError):self.ledger.reserve(other,self.project,u,100*MB)
        with self.assertRaises(QuotaError):self.ledger.settle(other,u,stored=True)
        self.ledger.settle(self.owner,u,stored=True);self.ledger.settle(self.owner,u,stored=True)
        with self.assertRaises(QuotaError):self.ledger.settle(self.owner,u,stored=False)
    def test_retained_and_reservation_reconcile(self):
        self.setup_owner(total=2*GB-100*MB)
        u=uid();self.ledger.reserve(self.owner,self.project,u,100*MB)
        with self.assertRaises(QuotaError):self.ledger.reconcile(self.owner,0,{})
        self.ledger.settle(self.owner,u,stored=True)
        with self.assertRaises(QuotaError):self.ledger.reserve(self.owner,self.project,uid(),1)
    def test_release_only_after_confirmation(self):
        self.setup_owner(total=2*GB-100*MB);u=uid()
        self.ledger.reserve(self.owner,self.project,u,100*MB)
        with self.assertRaises(QuotaError):self.ledger.reserve(self.owner,self.project,uid(),1)
        self.ledger.settle(self.owner,u,stored=False)
        self.ledger.reserve(self.owner,self.project,uid(),100*MB)
