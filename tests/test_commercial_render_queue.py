import tempfile,uuid,unittest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from urano.commercial_render_queue import RenderQueue
from urano.commercial_owner_ledger import QuotaError
def uid():return str(uuid.uuid4())
class QueueTests(unittest.TestCase):
 def setUp(self):
  self.dir=tempfile.TemporaryDirectory();self.addCleanup(self.dir.cleanup)
  self.now=1000;self.free,self.starter,self.pro=uid(),uid(),uid()
  self.plans={self.free:('free',None),self.starter:('starter','month1'),self.pro:('pro','month1')}
  self.q=RenderQueue(Path(self.dir.name)/'q.sqlite',entitlement=self.plans.__getitem__,clock=lambda:self.now)
 def test_priority_and_delays(self):
  f=self.q.submit(self.free,'push','a');s=self.q.submit(self.starter,'stage','b');p=self.q.submit(self.pro,'push','c')
  self.assertFalse(self.q.claim(self.free,f));self.assertTrue(self.q.claim(self.pro,p));self.now+=90
  self.assertFalse(self.q.claim(self.starter,s));self.q.finish(self.pro,p,1)
  self.assertFalse(self.q.claim(self.free,f));self.assertTrue(self.q.claim(self.starter,s))
  self.q.finish(self.starter,s,1);self.assertTrue(self.q.claim(self.free,f))
 def test_trial_and_owner_isolation(self):
  f=self.q.submit(self.free,'push','a',2);self.now+=60
  self.assertFalse(self.q.claim(self.pro,f));self.assertTrue(self.q.claim(self.free,f))
  self.q.finish(self.free,f,2);self.q.finish(self.free,f,2)
  with self.assertRaises(QuotaError):self.q.submit(self.free,'stage','b')
  with self.assertRaises(QuotaError):self.q.finish(self.pro,f,2)
 def test_new_billing_cycle(self):
  s=self.q.submit(self.starter,'stage','a');self.now+=25;self.assertTrue(self.q.claim(self.starter,s));self.q.finish(self.starter,s,1)
  with self.assertRaises(QuotaError):self.q.submit(self.starter,'stage','b')
  self.plans[self.starter]=('starter','month2');self.assertEqual(self.q.snapshot(self.starter)['counts'],{})
  self.q.submit(self.starter,'stage','b')
 def test_duplicate_and_concurrent_claim(self):
  p=self.q.submit(self.pro,'push','a');self.assertEqual(p,self.q.submit(self.pro,'push','a'))
  with ThreadPoolExecutor(max_workers=4) as pool:self.assertEqual(sum(pool.map(lambda _:self.q.claim(self.pro,p),range(4))),1)
  self.assertFalse(self.q.cancel(self.pro,p))
  self.q.finish(self.pro,p,0);self.assertNotEqual(p,self.q.submit(self.pro,'push','a'))
 def test_change_plan_cancels_waiting(self):
  s=self.q.submit(self.starter,'push','a');self.plans[self.starter]=('plus','month1')
  self.now+=60;self.assertFalse(self.q.claim(self.starter,s));self.assertEqual(self.q.snapshot(self.starter)['state'],'cancelled')
