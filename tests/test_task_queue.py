import unittest
from nexus.task_queue import DownloadQueue
class TestDownloadQueue(unittest.TestCase):
    def test_fifo(self):
        q=DownloadQueue(); q.add('a'); q.add('b'); self.assertEqual(q.start(),'a:latest'); self.assertIsNone(q.start()); q.finish(); self.assertEqual(q.start(),'b:latest')
    def test_duplicate(self):
        q=DownloadQueue(); self.assertTrue(q.add('a')); self.assertFalse(q.add('a:latest')); q.start(); self.assertFalse(q.add('a'))
    def test_limit_clear(self):
        q=DownloadQueue(1); q.add('a'); self.assertRaises(ValueError,q.add,'b'); q.start(); q.add('b'); q.clear(); self.assertEqual(q.active,'a:latest'); q.finish(); self.assertIsNone(q.start())
    def test_restart_recovers_active(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'queue.json'; q=DownloadQueue(path=p); q.add('a'); q.add('b'); q.start()
            r=DownloadQueue(path=p); self.assertEqual(r.start(),'a:latest'); r.finish()
            self.assertEqual(DownloadQueue(path=p).start(),'b:latest')
    def test_clear_persists(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'queue.json'; q=DownloadQueue(path=p); q.add('a'); q.clear(); self.assertIsNone(DownloadQueue(path=p).start())
