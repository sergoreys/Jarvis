import unittest
from unittest.mock import patch,MagicMock
from nexus import local_teacher as t
class Stability(unittest.TestCase):
    def test_normalize(self): self.assertEqual(t.normalize_model('qwen2.5'),'qwen2.5:latest')
    def test_retry(self):
        opener=MagicMock(); response=MagicMock(); response.__enter__.return_value=iter([b'{"status":"success"}']); opener.open.side_effect=[TimeoutError(),response]
        with patch.object(t,'build_opener',return_value=opener),patch.object(t,'installed',return_value=['x:latest']),patch.object(t.time,'sleep'):
            self.assertIn('x:latest',t.pull('x')); self.assertEqual(opener.open.call_count,2)
    def test_progress(self):
        p=t.PullProgress(); p.update(dict(digest='a',total=100,completed=100)); msg=p.update(dict(digest='b',total=100,completed=100)); self.assertIn('99.0%',msg); self.assertEqual(len(p.layers),2)
    def test_disk(self):
        import shutil
        with patch.object(shutil,'disk_usage',return_value=shutil._ntuple_diskusage(100,99,1)):
            with self.assertRaises(OSError):t.disk_preflight('x')
