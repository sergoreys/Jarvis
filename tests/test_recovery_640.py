import tempfile, unittest
from pathlib import Path
from nexus.recovery import seal,verify,prune,restore_missing
class RecoveryTests(unittest.TestCase):
    def test_retention_and_restore(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for i in range(5):
                p=root/'backups'/f'20261217_00000{i}_000000'; p.mkdir(parents=True); (p/'config.json').write_text(str(i)); seal(p)
            self.assertEqual(prune(root),2)
            self.assertTrue(restore_missing(root,'config.json')); self.assertEqual((root/'config.json').read_text(),'4'); self.assertFalse(restore_missing(root,'config.json'))
    def test_corruption(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); (p/'x').write_text('a'); seal(p); self.assertTrue(verify(p)); (p/'x').write_text('b'); self.assertFalse(verify(p))
