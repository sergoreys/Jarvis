import unittest
from nexus.help_content import GUIDE, help_text
class HelpTests(unittest.TestCase):
    def test_sections(self):
        self.assertEqual(set(GUIDE), {'Чат','База знаний','Обучение','Самообучение','Модель','Мониторинг','Настройки','Помощь'})
        for name in GUIDE:
            self.assertGreater(len(help_text(name)),300)
    def test_fallback(self):
        self.assertEqual(help_text('unknown'), GUIDE['Помощь'])
