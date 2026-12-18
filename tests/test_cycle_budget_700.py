import unittest, threading
from nexus.cycle_budget import CycleBudget, budget
class TestBudget(unittest.TestCase):
    def test_deadline(self):
        now=[0]; b=CycleBudget(None,1,lambda:now[0]); self.assertFalse(b.is_set()); now[0]=60; self.assertTrue(b.is_set()); self.assertTrue(b.expired)
    def test_manual(self):
        e=threading.Event(); b=CycleBudget(e,0); self.assertFalse(b.is_set()); e.set(); self.assertTrue(b.is_set()); self.assertFalse(b.expired)
    def test_disabled(self):
        self.assertIsNone(budget(None,{}))
    def test_invalid(self):
        with self.assertRaises(ValueError): CycleBudget(None,float('nan'))
