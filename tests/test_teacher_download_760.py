import unittest, threading
from unittest.mock import patch, MagicMock
from nexus import local_teacher as t
from nexus.cancellation import Cancelled
class DownloadTests(unittest.TestCase):
    def run_pull(self, lines, installed, stop=None):
        opener=MagicMock(); opener.open.return_value.__enter__.return_value=iter(lines)
        with patch.object(t.time,'sleep'),patch.object(t,'build_opener',return_value=opener),patch.object(t,'installed',return_value=installed):
            return t.pull('custom:3b',stop)
    def test_custom_verified(self):
        self.assertIn('custom:3b',self.run_pull([b'\n',b'{"status":"success"}'],['custom:3b']))
    def test_false_success(self):
        with self.assertRaises(RuntimeError): self.run_pull([b'{"status":"success"}'],[])
    def test_truncated(self):
        with self.assertRaises(RuntimeError): self.run_pull([b'{"status":"pulling","total":100,"completed":20}'],[])
    def test_cancel(self):
        stop=threading.Event(); stop.set()
        with self.assertRaises(Cancelled): self.run_pull([],[],stop)
    def test_bad_name(self):
        with self.assertRaises(ValueError): t.pull('../bad')
