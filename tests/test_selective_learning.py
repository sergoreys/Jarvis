import tempfile, unittest
from pathlib import Path
from nexus.knowledge_explorer import training_files
from nexus.sft import pairs
from nexus.train import load_corpus
class SelectiveTest(unittest.TestCase):
    def test_scope(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); folder=root/'topic'; folder.mkdir(); sub=folder/'sub'; sub.mkdir()
            a=folder/'a.txt'; a.write_text('Пользователь: Вопрос А\nАссистент: Ответ А',encoding='utf-8')
            b=sub/'b.md'; b.write_text('Пользователь: Вопрос Б\nАссистент: Ответ Б',encoding='utf-8')
            (root/'other.txt').write_text('Пользователь: Чужой вопрос\nАссистент: Чужой ответ',encoding='utf-8')
            self.assertEqual(training_files(root,a),[a]); self.assertEqual(training_files(root,folder),[a,b]); self.assertEqual(len(pairs(root,selected_paths=[a])),1)
            self.assertNotIn('Чужой',load_corpus(training_files(root,folder)))
            self.assertNotIn('Ответ Б',load_corpus([a]))
    def test_invalid(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            with self.assertRaises(ValueError):training_files(root,root)
            with self.assertRaises(ValueError):training_files(root,root.parent)
