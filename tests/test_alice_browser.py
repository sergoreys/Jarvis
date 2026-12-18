import unittest
from nexus.alice_browser import extract_rows
class AliceBrowser(unittest.TestCase):
    def test_code_block(self):
        self.assertEqual(extract_rows('json Копировать\n```json\n[{"question":"Что?","answer":"Ответ"}]\n```'), [('Что?','Ответ')])
    def test_partial(self):
        self.assertIsNone(extract_rows('[{"question":"Что?","answer":"Ответ"}'))
    def test_invalid(self):
        self.assertIsNone(extract_rows('[1,2,3]'))
