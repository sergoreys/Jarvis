import tempfile, unittest
from pathlib import Path
from nexus.dataset import export_dataset
from nexus.resources import check_ram
from nexus.train import load_corpus
class DatasetTests(unittest.TestCase):
    def test_export(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a.jsonl'; p.write_text('{"question":"Привет","answer":"Здравствуйте"}',encoding='utf-8'); out=Path(d)/'out.txt'; export_dataset([p],out); self.assertIn('Ассистент: Здравствуйте',load_corpus([out]))
    def test_ram(self):
        with self.assertRaises(MemoryError): check_ram({'ram_limit_gb':0.00001})
        check_ram({'ram_limit_gb':0})
if __name__=='__main__': unittest.main()
