import tempfile, unittest, threading
from pathlib import Path
from unittest.mock import patch
from nexus.internet_engine import next_query, record, history
from nexus.learning_engine import collect
class InternetTests(unittest.TestCase):
    def test_rotation(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(next_query(d,'Русский язык'),'Русский язык')
            self.assertEqual(next_query(d,'Математика'),'Математика')
            self.assertIn('определения',next_query(d,'Русский язык'))
    def test_history(self):
        with tempfile.TemporaryDirectory() as d:
            record(d,'Тема','Запрос','Яндекс','результаты',3)
            self.assertIn('Яндекс | Запрос | результаты | 3',history(d))
    def test_cancel(self):
        with tempfile.TemporaryDirectory() as d,patch('nexus.learning_engine.browser_search') as search:
            stop=threading.Event(); stop.set()
            self.assertEqual(collect('Тема',Path(d),None,stop),0); search.assert_not_called()
