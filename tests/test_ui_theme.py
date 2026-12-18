import unittest
from nexus.ui_theme import stylesheet,normalize_theme
from nexus.journal import render_event
class ThemeTests(unittest.TestCase):
    def test_theme(self):
        self.assertEqual(normalize_theme('invalid'),'dark')
        self.assertIn('#ffffff',stylesheet('light'))
        self.assertIn('#151b26',stylesheet('dark'))
        self.assertEqual(stylesheet('light').count('{'),stylesheet('dark').count('{'))
    def test_journal(self):
        self.assertIn('#243247',render_event(('00:00','info','<test>'),True))
        self.assertIn('&lt;test&gt;',render_event(('00:00','info','<test>')))
