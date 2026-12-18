import unittest,tempfile,threading
from pathlib import Path
from nexus.evaluation_engine import *
class Evaluation(unittest.TestCase):
 def test_gate(self):
    a=dict(correct=1,rows=[dict(passed=True),dict(passed=False)])
    b=dict(correct=1,rows=[dict(passed=False),dict(passed=True)])
    self.assertFalse(permits(a,b)); self.assertTrue(permits(a,a))
 def test_backup_history(self):
    with tempfile.TemporaryDirectory() as d:
      p=Path(d); (p/'latest.pt').write_bytes(b'old'); b=backup_checkpoint(p); (p/'latest.pt').write_bytes(b'new'); self.assertEqual(b.read_bytes(),b'old'); record(p,{'correct':0}); self.assertEqual(json.loads((p/'evaluation.jsonl').read_text())['before']['correct'],0)
 def test_real_model(self):
    import torch
    from nexus.model import TinyGPT
    from nexus.tokenizer import ByteBPE
    torch.set_num_threads(1); t=ByteBPE(); m=TinyGPT(t.vocab_size,dict(block_size=16,n_embd=8,n_head=2,n_layer=1,dropout=0.))
    r=evaluate(m,t); self.assertEqual(r['total'],10); self.assertTrue(m.training); self.assertEqual(r,evaluate(m,t))

 def test_normalization_and_wrappers(self):
    for a in ('Низкий.', 'НИЗКИЙ', 'Ни\u200bзкий.', 'Антоним — низкий.', 'Противоположное слово — низкий.'):
        self.assertTrue(grade(a,'низкий')[0],repr(a))
    for a in ('не низкий','низкий или большой','большой',''):
        self.assertFalse(grade(a,'низкий')[0])
 def test_extended_cases(self):
    self.assertEqual(len(EXTENDED_CASES),100)
    self.assertEqual(len(set(c[1] for c in EXTENDED_CASES)),100)
