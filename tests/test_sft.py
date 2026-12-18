import tempfile, unittest, threading
from pathlib import Path
from nexus.sft import example, split_pairs, pairs, run
from nexus.tokenizer import ByteBPE
class SFT(unittest.TestCase):
    def test_mask(self):
        t=ByteBPE(); x,y=example(t,'Q','A',128); n=len(t.encode('Пользователь: Q\nАссистент: ')); self.assertEqual(y[:n-1],[-100]*(n-1)); self.assertEqual(y[n-1],65); self.assertEqual(y[-1],-100)
    def test_split(self):
        a,b=split_pairs([(str(i),'a') for i in range(8)]+[('0','b')]); self.assertFalse({q for q,_ in a}&{q for q,_ in b})
    def test_long(self): self.assertIsNone(example(ByteBPE(),'Q'*100,'A',16))
    def test_training(self):
        import torch
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); (root/'data').mkdir(); folder=root/'checkpoints'
            (root/'data'/'dialogues.txt').write_text(''.join(f'Пользователь: {i}\nАссистент: Да.\n' for i in range(10)),encoding='utf-8')
            self.assertEqual(len(pairs(root/'data')),10)
            cfg=dict(block_size=128,n_embd=16,n_head=2,n_layer=1,dropout=0.,vocab_target=256,device='cpu',cpu_threads=1,ram_limit_gb=0,max_iters=2,batch_size=2,learning_rate=.0003,adaptive_resources=False)
            events=[]; result=run(root,folder,cfg,report=events.append); self.assertEqual(len([e for e in events if e['kind']=='step']),2); self.assertTrue((folder/'latest.pt').exists(),result)
            before=(folder/'latest.pt').read_bytes(); stop=threading.Event(); stop.set(); run(root,folder,cfg,stop); self.assertEqual(before,(folder/'latest.pt').read_bytes())
