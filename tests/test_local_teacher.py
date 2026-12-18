import unittest,tempfile,json
from unittest.mock import patch
from pathlib import Path
from types import SimpleNamespace
from nexus import local_teacher as t
class TeacherTests(unittest.TestCase):
    def test_recommend(self):
        self.assertEqual(t.recommend(8),'qwen2.5:1.5b')
    def test_generate(self):
        with tempfile.TemporaryDirectory() as d, patch.object(t,'installed',return_value=['qwen2.5:1.5b']),patch('psutil.virtual_memory',return_value=SimpleNamespace(available=4*2**30)),patch.object(t,'request',side_effect=[{'models':[{'name':'qwen2.5:1.5b','size':2**30}]},{'message':{'content':'[{"question":"Привет","answer":"Здравствуйте"}]'}}]),patch.object(t,'unload') as u:
            t.generate(d,'qwen2.5:1.5b','Общение',1,2)
            self.assertEqual(len(list(Path(d).glob('teacher_review/*.json'))),1);u.assert_called_once()
    def test_unload_on_error(self):
        with tempfile.TemporaryDirectory() as d,patch.object(t,'installed',return_value=['x']),patch('psutil.virtual_memory',return_value=SimpleNamespace(available=4*2**30)),patch.object(t,'request',side_effect=[{'models':[{'name':'x','size':2**30}]},RuntimeError('test')]),patch.object(t,'unload') as u:
            with self.assertRaises(RuntimeError):t.generate(d,'x','Тема',1,2)
            u.assert_called_once_with('x')
