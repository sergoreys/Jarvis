import unittest
from nexus.websearch import Results
from nexus.auto_train import in_window
class Tests(unittest.TestCase):
    def test_search(self):
        p=Results();p.feed('<a class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.com">Example</a><a class="result__snippet">Text</a>');self.assertEqual(p.rows,[['https://example.com','Example','Text']])
    def test_window(self):
        self.assertTrue(in_window('01:00','23:00','07:00'));self.assertFalse(in_window('12:00','23:00','07:00'))
if __name__=='__main__':unittest.main()
