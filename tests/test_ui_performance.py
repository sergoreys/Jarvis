import unittest
from nexus.ui_performance import TickMetrics
class TickTests(unittest.TestCase):
    def test_empty(self):self.assertIn('нет измерений',TickMetrics().report())
    def test_bounded(self):
        m=TickMetrics(2)
        for v in (.001,.02,.2,float('nan'),-1):m.add(v)
        self.assertEqual(list(m.samples),[20,200]);self.assertIn('110.0 мс',m.report());self.assertIn('Дольше 100 мс: 1',m.report())
