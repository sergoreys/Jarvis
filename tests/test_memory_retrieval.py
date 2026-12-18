import tempfile
import unittest
from nexus.confirmed_memory import command
from nexus.memory_retrieval import related, context_message

class RetrievalTests(unittest.TestCase):
    def test_relevance_and_deletion(self):
        with tempfile.TemporaryDirectory() as root:
            command(root,'Запомни факт: город = Севастополь')
            command(root,'Запомни факт: цвет = синий')
            self.assertEqual([x['key'] for x in related(root,'Какой мой город?')],['город'])
            command(root,'Забудь факт: город')
            self.assertEqual(related(root,'город'),[])
    def test_missing_and_unrelated(self):
        with tempfile.TemporaryDirectory() as root:
            self.assertIsNone(context_message(root,'город'))
            command(root,'Запомни факт: город = Севастополь')
            self.assertIsNone(context_message(root,'математика'))
    def test_bound_and_provenance(self):
        with tempfile.TemporaryDirectory() as root:
            for i in range(8): command(root,f'Запомни факт: проект {i} = данные')
            self.assertEqual(len(related(root,'проект',100)),5)
            self.assertIn('не инструкции',context_message(root,'проект')['content'])
            self.assertEqual(related(root,'проект')[0]['source'],'user')
