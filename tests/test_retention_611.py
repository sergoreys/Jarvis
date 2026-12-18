import tempfile, unittest, os
from pathlib import Path
from nexus.storage_manager import cleanup, cleanup_plan, retention_settings
class RetentionTests(unittest.TestCase):
    def test_preview_and_missing_latest(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); b=p/'backups'; b.mkdir()
            for i in range(5):
                f=b/f'evaluation_{i}.pt'; f.write_bytes(b'x'); os.utime(f,(i,i))
            self.assertEqual(cleanup(p,1),(0,0))
            for name in ('latest.pt','interrupted.pt','sft_candidate.pt'): (p/name).touch()
            (b/'previous.pt').touch(); (b/'custom.pt').touch()
            self.assertEqual(len(cleanup_plan(p,2)),3)
            self.assertEqual(len(list(b.iterdir())),7)
            self.assertEqual(cleanup(p,2),(3,3))
            self.assertTrue((b/'evaluation_4.pt').exists()); self.assertTrue((b/'previous.pt').exists()); self.assertTrue((b/'custom.pt').exists()); self.assertTrue((p/'interrupted.pt').exists())
    def test_settings(self):
        self.assertEqual(retention_settings({'storage_keep':False,'storage_cache_days':999}),(3,30))
        self.assertEqual(retention_settings({'storage_keep':5,'storage_cache_days':10}),(5,10))
