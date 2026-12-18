import tempfile, unittest
from pathlib import Path
from nexus.evolution_engine import assess
from nexus.evaluation_engine import CASES, record
from nexus.intelligence_profiles import slot
class Evolution(unittest.TestCase):
 def test_promotion(self):
    with tempfile.TemporaryDirectory() as d:
      p=slot(d,1); p.mkdir(); ck=p/'latest.pt'; ck.write_bytes(b'old')
      def check(ram=8,free=2):return assess(d,1,ram,8,False,free)
      self.assertFalse(check()['ready'])
      rows=[dict(question=q,expected=a,passed=True) for _,q,a in CASES]
      record(p,dict(rows=rows,correct=10)); self.assertTrue(check()['ready']); self.assertEqual(check()['target'],2)
      self.assertFalse(check(4)['ready']); self.assertFalse(check(free=.5)['ready']); self.assertEqual(ck.read_bytes(),b'old'); self.assertFalse(slot(d,2).exists())
      rows[8]['passed']=rows[9]['passed']=False; record(p,dict(rows=rows,correct=8)); self.assertFalse(check()['ready'])
 def test_stale(self):
    import os,time
    with tempfile.TemporaryDirectory() as d:
      p=slot(d,1); p.mkdir(); ck=p/'latest.pt'; ck.write_bytes(b'old')
      record(p,dict(rows=[dict(question=q,expected=a,passed=True) for _,q,a in CASES],correct=10)); os.utime(ck,(time.time()+5,time.time()+5)); self.assertFalse(assess(d,1,8,8,False,2)['ready'])
