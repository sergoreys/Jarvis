import unittest
import tempfile
from unittest.mock import patch, Mock
from nexus.task_engine import plan,execute,MARKER
class TaskEngineTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
    def test_plan(self):
        self.assertEqual(plan('Найди цены в интернете и подготовь Excel и PDF')[2],('excel','pdf'))
        self.assertIsNone(plan('Не найди цены в интернете и подготовь Excel'))
        self.assertIsNone(plan('Найди цены в интернете и подготовь Excel или PDF'))
    @patch("nexus.task_validation.verify")
    def test_chain(self, verify):
        with patch('nexus.artifact_workspace.command',side_effect=['Файл создан: a.xlsx','Файл создан: b.pdf']) as create:
            out=execute(self.tmp.name,('цены','подготовь Excel и PDF',('excel','pdf')),'m',Mock(),lambda q:'данные'+MARKER+'[1] https://example.org')
            self.assertEqual(create.call_count,2)
            self.assertIn('данные',create.call_args.args[1]); self.assertIn('b.pdf',out)
    def test_failure(self):
        with patch('nexus.artifact_workspace.command') as create:
            out=execute(self.tmp.name,('цены','Excel',('excel',)),'m',Mock(),lambda q:'Поиск недоступен')
            create.assert_not_called(); self.assertIn('Файлы не созданы',out)
    @patch("nexus.task_validation.verify")
    def test_partial(self, verify):
        with patch('nexus.artifact_workspace.command',side_effect=[ValueError(), ValueError(), 'Файл создан: b.pdf']):
            out=execute(self.tmp.name,('цены','Excel и PDF',('excel','pdf')),'m',Mock(),lambda q:'данные'+MARKER+'[1] https://example.org')
            self.assertIn('не создан',out); self.assertIn('b.pdf',out)
