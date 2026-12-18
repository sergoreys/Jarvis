import unittest,tempfile,json
from pathlib import Path
from nexus.stability import route,atomic_json,backup_due,source_signals,diagnostics
class Stability(unittest.TestCase):
    def test_route(self):
        self.assertEqual(route('2+2',[],{'smart_router':True}),'calculator')
        self.assertEqual(route('2+2',[],{'smart_router':True,'web_mode':'online'}),'web')
        self.assertEqual(route('hello',[],{}),'native')
        self.assertEqual(route('hello',[],{'web_mode':'auto'}),'web')
    def test_atomic(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'config.json';atomic_json(p,{'x':1});self.assertEqual(json.loads(p.read_text()),{'x':1});self.assertEqual(len(list(Path(d).iterdir())),1)
    def test_due(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertTrue(backup_due(d,100));(Path(d)/'last_auto_backup').write_text('100');self.assertFalse(backup_due(d,200));self.assertTrue(backup_due(d,86500))
    def test_source(self):self.assertFalse(source_signals('https://example.gov')['verified'])
    def test_diagnostics(self):
        with tempfile.TemporaryDirectory() as d:self.assertIn('Свободно',diagnostics(d))
