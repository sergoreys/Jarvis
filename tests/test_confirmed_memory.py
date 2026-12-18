import tempfile, unittest
from nexus.confirmed_memory import command
class ConfirmedMemoryTests(unittest.TestCase):
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as root:
            self.assertIn('Сохранено',command(root,'Запомни факт: Город = Севастополь'))
            self.assertEqual(command(root,'Вспомни факт: город'),'Со слов пользователя: Севастополь')
            self.assertIn('удалена',command(root,'Забудь факт: город'))
            self.assertIn('не найдена',command(root,'Вспомни факт: город'))
    def test_explicit_only(self):
        with tempfile.TemporaryDirectory() as root:
            self.assertIsNone(command(root,'Город = Севастополь'))
            self.assertIn('Формат',command(root,'Запомни факт: город'))
    def test_literal(self):
        with tempfile.TemporaryDirectory() as root:
            command(root,"Запомни факт: x = '; DROP TABLE facts; --")
            self.assertIn('DROP TABLE',command(root,'Вспомни факт: x'))
