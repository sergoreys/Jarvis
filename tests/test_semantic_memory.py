import unittest,tempfile
from nexus.confirmed_memory import command
from nexus.semantic_memory import hybrid,is_embedding
from nexus.reasoning import needs_plan
class SemanticTests(unittest.TestCase):
    def test_semantic_and_delete(self):
        with tempfile.TemporaryDirectory() as root:
            command(root,'Запомни факт: автомобиль = Лада')
            req=lambda *a:{'embeddings':[[1,0],[1,0]]}
            self.assertEqual(hybrid(root,'машина','bge-m3',req,[])[0]['key'],'автомобиль')
            command(root,'Забудь факт: автомобиль')
            self.assertEqual(hybrid(root,'машина','bge-m3',req,[]),[])
    def test_invalid_fallback(self):
        with tempfile.TemporaryDirectory() as root:
            command(root,'Запомни факт: автомобиль = Лада')
            lexical=[{'key':'автомобиль','value':'Лада','source':'user'}]
            self.assertEqual(hybrid(root,'машина','bge-m3',lambda *a:{'embeddings':[[1],[float('nan')]]},lexical),lexical)
    def test_routing(self):
        self.assertTrue(needs_plan('Составь план развития'))
        self.assertFalse(needs_plan('Быстрый ответ: составь план'))
        self.assertFalse(needs_plan('Привет'))
        self.assertTrue(is_embedding('bge-m3:latest'))
        self.assertFalse(is_embedding('qwen2.5:7b'))
