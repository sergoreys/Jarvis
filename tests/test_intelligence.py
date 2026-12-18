import unittest,tempfile
from pathlib import Path
from nexus.knowledge import Store
from nexus.intelligence import memories,forget,knowledge_map,code_topic
from nexus.journal import classify,render_event
class IntelligenceTest(unittest.TestCase):
    def test_memory(self):
        with tempfile.TemporaryDirectory() as d:
            s=Store(Path(d)/'db'); s.add('Память пользователя: 1','важный факт'); s.add('документ','другой факт'); self.assertEqual(len(memories(s)),1); forget(s,'Память пользователя: 1'); self.assertEqual(memories(s),[]); self.assertEqual(len(knowledge_map(s)),1)
    def test_journal(self):
        self.assertEqual(classify('HTTP 429'),'warning'); self.assertEqual(classify('Веса сохранены'),'success'); self.assertIn('&lt;script&gt;',render_event(('12:00','info','<script>')))
    def test_code(self): self.assertIn('C#',code_topic('file.cs'))
