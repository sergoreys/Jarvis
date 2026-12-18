import json,tempfile,unittest
from pathlib import Path
from nexus.teacher_engine import prompt,parse,approve
from nexus.sft import pairs
class TeacherTests(unittest.TestCase):
    def test_prompt(self):
        self.assertIn('Русский язык',prompt('Русский язык',10))
        with self.assertRaises(ValueError):prompt('x',51)
    def test_parse(self):
        self.assertEqual(parse('```json\n[{"question":"Привет", "answer":"Здравствуйте"}]\n```'), [('Привет','Здравствуйте')])
    def test_invalid(self):
        for raw in ('{}','[]','[{"question":"a","answer":""}]','[{"question":"a","answer":"Ассистент: x"}]'):
            with self.assertRaises(ValueError):parse(raw)
    def test_approval(self):
        with tempfile.TemporaryDirectory() as d:
            rows=[('Привет','Здравствуйте')]
            with self.assertRaises(ValueError):approve(d,rows)
            self.assertEqual(list(Path(d).iterdir()),[])
            self.assertEqual(approve(d,rows,True),1)
            self.assertEqual(approve(d,[('ПРИВЕТ','Добрый день')],True),0)
            self.assertEqual(pairs(d),rows)
