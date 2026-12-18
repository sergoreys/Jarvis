import unittest,tempfile,json
from pathlib import Path
from nexus.json_import import import_files
from nexus.teacher_engine import parse
from nexus.sft import pairs
class ImportTests(unittest.TestCase):
    def test_large(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'input.json'; root=Path(d)/'data'
            p.write_text(json.dumps([dict(question=f'Вопрос {i}',answer='Ответ') for i in range(1201)],ensure_ascii=False),encoding='utf-8')
            import_files(root,[p]); self.assertEqual(len(pairs(root)),1201)
            import_files(root,[p]); self.assertEqual(len(pairs(root)),1201)
    def test_repair(self):
        self.assertEqual(parse('[{"question":"a,}","answer":"b",},]'),[('a,}','b')])
