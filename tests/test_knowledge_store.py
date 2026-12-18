import tempfile, unittest
from nexus.knowledge_store import command,save
class ArchiveTests(unittest.TestCase):
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as root:
            k=save(root,'тема','отчёт')
            self.assertIn(k,command(root,'архив исследований',[]))
            self.assertIn('отчёт',command(root,'открой исследование:'+k,[]))
            self.assertEqual('Удалено.',command(root,'удали исследование:'+k,[]))
            self.assertEqual('Архив пуст.',command(root,'архив исследований',[]))
    def test_explicit(self):
        with tempfile.TemporaryDirectory() as root:
            self.assertIsNone(command(root,'привет',[]))
            self.assertIn('Нет',command(root,'сохрани исследование',[('Вы','привет'),('NEXUS','ответ')]))
            h=[('Вы','Найди в интернете тему'),('NEXUS','Ответ\n\nВыдержки поиска (полные страницы не проверены):\n[1] https://example.org')]
            self.assertIn('сохранено',command(root,'сохрани исследование',h))
