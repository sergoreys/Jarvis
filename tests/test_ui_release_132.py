import ast
import importlib.util
import unittest
from pathlib import Path
from nexus.ui_state import recent_messages,action_positions,ResourceHistory,chat_mode
from nexus.adaptive_performance import context_budget
from nexus.semantic import similarity,scorer
from nexus.help_content import help_text

class PresentationTests(unittest.TestCase):
    def test_chat_budget(self):
        rows=[('Вы',str(i)) for i in range(100)]
        self.assertEqual(len(recent_messages(rows)),60)
        self.assertEqual(recent_messages(rows)[-1],rows[-1])
        self.assertIn('сокращён',recent_messages([('NEXUS','x'*100)],char_budget=10)[0][1])
    def test_action_grid(self):
        titles=['Короткая','Короткая 2','длинная кнопка '*4,'Новая']
        self.assertEqual(list(action_positions(titles)),[(0,0,1),(0,1,1),(1,0,2),(2,0,1)])
    def test_missing_gpu_and_bound(self):
        h=ResourceHistory(2);h.add(20,30,None);h.add(25,40,101);h.add(40,50,float('nan'))
        self.assertEqual(h.series(),[[25.,40.],[40.,50.],[100,None]])
    def test_mode(self):
        self.assertEqual(chat_mode(None),'standard')
        self.assertEqual(chat_mode('universal'),'standard')
    def test_new_help(self):
        self.assertIn('Ctrl+Enter',help_text('Чат'))
        self.assertIn('Продолжить загрузки',help_text('Самообучение'))
        self.assertIn('График качества ответов',help_text('Модель'))
    def test_no_duplicate_send(self):
        source=Path(__file__).resolve().parents[1]/'nexus'/'qt_ui.py'
        tree=ast.parse(source.read_text(encoding='utf-8')); window=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='Window')
        funcs=[n.name for n in window.body if isinstance(n,ast.FunctionDef)]
        self.assertEqual(len(funcs),len(set(funcs)))
        self.assertIn('dispatch_chat',funcs)
        self.assertIn('expand_library',funcs)

class PerformanceTests(unittest.TestCase):
    def test_scorer_equivalence(self):
        for q in ('программирование python','абв',''):
            score=scorer(q)
            for b in ('программирование python','суп','абв',''):
                self.assertAlmostEqual(score(b),similarity(q,b),places=12)
    def test_context_budget(self):
        self.assertEqual(context_budget([{'content':'hi'}]),4096)
        self.assertEqual(context_budget([{'content':'x'*1300}]),8192)
    @unittest.skipUnless(importlib.util.find_spec('torch'),'PyTorch unavailable')
    def test_last_logits_and_generation(self):
        import torch
        from nexus.model import TinyGPT
        torch.manual_seed(7)
        model=TinyGPT(16,dict(n_embd=8,n_head=2,block_size=8,n_layer=1,dropout=0)).eval(); x=torch.tensor([[1,2,3]])
        with torch.no_grad():
            logits,_=model(x);torch.testing.assert_close(model.last_logits(x),logits[:,-1,:])
        out=model.generate(x,12); self.assertEqual(tuple(out.shape),(1,15));torch.testing.assert_close(out[:,:3],x)

class IndexCacheTests(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec('numpy'),'numpy unavailable')
    def test_exact_snapshot_invalidation(self):
        from nexus.vector_index import VectorIndex
        v=VectorIndex(); rows=[('a','программирование python'),('b','кулинария суп')]
        self.assertEqual(v.search(rows,'программирование',1)[0][0],'a')
        first=v.matrix; v.search(list(rows),'кулинария',1); self.assertIs(v.matrix,first)
        changed=[('a','кулинария суп'),('b','программирование python')]
        self.assertEqual(v.search(changed,'программирование',1)[0][0],'b'); self.assertIsNot(v.matrix,first)
