import unittest,tempfile,json
from pathlib import Path
from unittest.mock import patch
from nexus.developer_studio import import_sources,revise
class ImportTests(unittest.TestCase):
    def test_import(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); (p/'main.py').write_text('pass'); (p/'secret.txt').write_text('secret')
            self.assertEqual([x['path'] for x in json.loads(import_sources(p))['files']],['main.py'])
    def test_real_symlink(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); (p/'main.py').write_text('pass')
            try:
                (p/'link.py').symlink_to(p/'main.py')
            except OSError as exc:
                if getattr(exc,'winerror',None)==1314:
                    self.skipTest('Windows account lacks symlink privileges')
                raise
            self.assertEqual([x['path'] for x in json.loads(import_sources(p))['files']],['main.py'])
    def test_reparse_point(self):
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); (p/'main.py').write_text('pass'); linked=p/'link.py'; linked.write_text('private')
            original=Path.lstat
            def attrs(path):
                st=original(path)
                if path==linked:
                    return SimpleNamespace(st_mode=st.st_mode,st_file_attributes=1024)
                return st
            with patch.object(Path,'lstat',attrs):
                self.assertEqual([x['path'] for x in json.loads(import_sources(p))['files']],['main.py'])
    def test_limit(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d)/'main.py').write_text('x'*25000)
            with self.assertRaises(ValueError):import_sources(d)
    def test_revision(self):
        with tempfile.TemporaryDirectory() as d,patch('nexus.developer_studio.develop') as f:
            p=Path(d)/'main.py'; p.write_text('pass'); revise(d,d,'add test'); self.assertIn('main.py',f.call_args.args[1]); self.assertEqual(p.read_text(),'pass')
