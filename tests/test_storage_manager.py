import unittest,tempfile,os
from pathlib import Path
from nexus.storage_manager import inventory,delete_level,cleanup
class StorageTests(unittest.TestCase):
    def test_delete_legacy_preserves_other_levels(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); (p/'latest.pt').write_bytes(b'old'); (p/'level_2').mkdir(); (p/'level_2/latest.pt').write_bytes(b'new'); (p/'unknown.txt').write_text('keep')
            with self.assertRaises(ValueError):delete_level(p,2,2)
            self.assertEqual(delete_level(p,0,2),(1,3)); self.assertTrue((p/'level_2/latest.pt').exists()); self.assertTrue((p/'unknown.txt').exists())
    def test_untrained_protected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); (p/'latest.pt').touch()
            with self.assertRaises(ValueError):delete_level(p,0,1)
    def test_cleanup(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); (p/'backups').mkdir(); (p/'token_cache_v1').mkdir(); (p/'latest.pt').touch(); (p/'interrupted.pt').touch()
            for i in range(5):
                f=p/'backups'/f'evaluation_{i}.pt'; f.write_bytes(b'x'); os.utime(f,(i,i))
            (p/'backups/previous.pt').touch(); f=p/'token_cache_v1'/('a'*64+'.pt'); f.write_bytes(b'x'); os.utime(f,(0,0))
            self.assertEqual(cleanup(p,now=40*86400),(3,3)); self.assertEqual(inventory(p)[0]['backups'],4); self.assertTrue((p/'interrupted.pt').exists())
