import unittest,tempfile,json
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
from nexus.smart_intelligence import available_model
from nexus.optimization import efficiency_report
class Optimization(unittest.TestCase):
    @patch('nexus.adaptive_performance.memory_snapshot',return_value={'vram_free':0})
    @patch('psutil.virtual_memory',return_value=SimpleNamespace(available=8*2**30))
    @patch('nexus.ollama_manager.inventory',return_value=[('small',2**30),('large',20*2**30)])
    def test_inventory(self,*args):
        self.assertTrue(available_model({'ollama_model':'small'}))
        self.assertFalse(available_model({'ollama_model':'large'}))
        self.assertFalse(available_model({'ollama_model':'missing'}))
    def test_report(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIn('Нет',efficiency_report(d))
            (Path(d)/'exam_metrics.jsonl').write_text('bad\n'+json.dumps(dict(before=1,after=2,total=10,seconds=1800)))
            self.assertIn('+20.00',efficiency_report(d))
