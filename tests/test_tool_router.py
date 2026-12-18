import unittest
from nexus.tool_router import route

class ToolRouterTests(unittest.TestCase):
    def test_artifacts(self):
        for q,fmt in [('Подготовь отчёт в Word','word'),('Составь презентацию PowerPoint','powerpoint'),('Сделай таблицу Excel','excel'),('Создай PDF: отчёт','pdf')]:
            r=route(q); self.assertEqual(r.tool,'artifact'); self.assertIn(fmt,r.query.lower())
    def test_research(self):
        self.assertEqual(route('Найди цены в интернете').query,'Найди в интернете: цены')
    def test_no_side_effect(self):
        for q in ['Как создать Word?', 'Не создавай PDF', 'Создай Word или PDF','Расскажи про Excel','Сделай отчёт без PDF','Подготовь пример команды Word','Сделай отчёт\nв Word']:
            self.assertEqual(route(q).tool,'chat',q)
