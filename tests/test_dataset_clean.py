import unittest, tempfile, threading
from pathlib import Path
from nexus.dataset_clean import clean_text, prepare, audit
from nexus.cancellation import Cancelled
class DatasetCleanTests(unittest.TestCase):
    def test_metadata(self):
        self.assertEqual(clean_text('Привет!\nИсточник: https://example.org\nЛицензия: CC BY-SA\n%83%D0%BA\n'), 'Привет!')
    def test_dedup(self):
        text,s=prepare(['Привет мир','Привет  мир','https://example.org'])
        self.assertEqual(text,'Привет мир'); self.assertEqual((s.duplicates,s.empty),(1,1))
    def test_dialogue(self):
        self.assertEqual(clean_text('Пользователь: Привет\nАссистент: Здравствуйте!'),'Пользователь: Привет\nАссистент: Здравствуйте!')
    def test_original(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a.txt'; p.write_bytes('Русский язык'.encode('cp1251')); before=p.read_bytes(); self.assertIn('Прочитано: 1',audit([p])); self.assertEqual(p.read_bytes(),before)
    def test_cancel(self):
        stop=threading.Event(); stop.set()
        with self.assertRaises(Cancelled): prepare(['abc'],stop)
