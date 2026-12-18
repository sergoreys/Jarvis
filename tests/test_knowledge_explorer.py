import tempfile, unittest
from pathlib import Path
from nexus.knowledge_explorer import create_folder,relocate
class ExplorerTests(unittest.TestCase):
    def test_move(self):
        with tempfile.TemporaryDirectory() as d:
            r=Path(d); a=create_folder(r,r,'Русский'); b=create_folder(r,a,'Диалоги'); p=r/'test.txt'; p.write_text('hello'); q=relocate(r,p,b); self.assertEqual(q.read_text(),'hello'); self.assertFalse(p.exists())
    def test_invalid(self):
        with tempfile.TemporaryDirectory() as d:
            r=Path(d); a=create_folder(r,r,'A'); b=create_folder(r,a,'B')
            for name in ('../bad','CON','a/b'):
                with self.assertRaises(ValueError): create_folder(r,r,name)
            with self.assertRaises(ValueError): relocate(r,a,b)
            with self.assertRaises(ValueError): create_folder(r,r.parent,'bad')
