import tempfile
import unittest
from nexus.evaluation_engine import grade, permits
from nexus.storage_manager import cleanup


class Regression610Tests(unittest.TestCase):
    def test_numeric_sign_and_decimal(self):
        self.assertTrue(grade('Ответ: 43.','43')[0])
        self.assertTrue(grade('−43','-43')[0])
        self.assertFalse(grade('-43','43')[0])
        self.assertFalse(grade('4.3','43')[0])

    def test_gate_mismatched_cases(self):
        a={'correct':1,'rows':[{'question':'a','passed':True}]}
        b={'correct':1,'rows':[{'question':'b','passed':True}]}
        self.assertFalse(permits(a,b))
        self.assertFalse(permits(a,{'correct':1,'rows':[]}))
        self.assertFalse(permits(a,{'correct':2,'rows':a['rows']}))

    def test_invalid_cleanup(self):
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaises(ValueError):
                cleanup(root,cache_days=-1)
