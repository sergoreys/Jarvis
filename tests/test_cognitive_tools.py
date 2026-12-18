from contextlib import closing
import unittest,tempfile,sqlite3
from pathlib import Path
from nexus.cognitive_tools import calculate, direct_expression, tool_answer
from nexus.universal_core import answer
class CognitiveToolsTests(unittest.TestCase):
    def test_math(self):
        self.assertEqual(calculate('2*(3+4)'),14)
        self.assertEqual(direct_expression('Вычисли 2×3?'),'2*3')
    def test_reject(self):
        for q in ['__import__("os")','2**100000','(1).__class__','True','1e999']:
            with self.assertRaises(ValueError):calculate(q)
    def test_offline(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIn('= 14',answer(d,'2*(3+4)'))
            with closing(sqlite3.connect(Path(d)/'verified_tools.sqlite3')) as db, db:self.assertEqual(db.execute('SELECT result FROM calculations').fetchone()[0],'14')
    def test_other(self):
        self.assertIsNone(tool_answer('.', 'Напиши программу'))
        self.assertIn('Не удалось',tool_answer('.', '1/0'))
