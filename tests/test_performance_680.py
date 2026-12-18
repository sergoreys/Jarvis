import unittest
from nexus.adaptive_performance import fits_model,reduced_batch,gain_per_hour
from nexus.exam import extended_cases
class Performance680(unittest.TestCase):
    def test_budget(self):
        g=2**30
        self.assertTrue(fits_model(4*g,4*g,4*g)); self.assertFalse(fits_model(8*g,2*g,2*g))
    def test_batch(self):
        self.assertEqual(reduced_batch(5),2); self.assertEqual(reduced_batch(1),1)
    def test_gain(self):
        self.assertEqual(gain_per_hour(2,3,10,1800),20); self.assertIsNone(gain_per_hour(0,0,0,0))
    def test_exam(self):
        self.assertEqual(len(extended_cases(1)),18); self.assertEqual(extended_cases(1),extended_cases(1))
