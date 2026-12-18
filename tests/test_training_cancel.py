"""Small actual gradient-step test, without touching the user's model."""
import json, tempfile, threading, unittest
from pathlib import Path
from unittest.mock import patch
import torch
from nexus import train

class TrainingCancellation(unittest.TestCase):
    def test_quality_gate_preserves_latest_on_stop(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); data=root/'data'; ckpt=root/'checkpoints';data.mkdir()
            # Diverse deterministic corpus: repeated identical text collapses under BPE.
            import random
            rng=random.Random(42)
            body='\n'.join(f'Пример {i}: '+''.join(rng.choices('абвгдежзиклмнопрстуфхцчшщэюя0123456789',k=64)) for i in range(128))
            (data/'a.txt').write_text(body,encoding='utf-8')
            from nexus.tokenizer import ByteBPE
            self.assertGreater(len(ByteBPE.from_text(body).encode(body)), 100)
            cfg=dict(seed=1,batch_size=1,block_size=8,max_iters=1,eval_interval=1,learning_rate=.001,eval_iters=1,n_embd=16,n_head=2,n_layer=1,dropout=0,device='cpu',cpu_threads=1,ram_limit_gb=0,adaptive_resources=False,gradient_accumulation=1,early_stopping=False)
            (root/'config.json').write_text(json.dumps(cfg))
            with patch.multiple(train,ROOT=root,DATA=data,CKPT=ckpt):
                train.main()
                original=(ckpt/'latest.pt').read_bytes()
                stop=threading.Event(); events=[]
                def report(event):
                    events.append(event)
                    if event['kind']=='step':stop.set()
                result=train.main(stop,quality_gate=True,report=report)
                self.assertIn('Остановлено',result)
                self.assertEqual((ckpt/'latest.pt').read_bytes(),original)
                candidate=torch.load(ckpt/'interrupted.pt',map_location='cpu',weights_only=True)
                self.assertEqual(candidate['iteration'],2)
                self.assertTrue(any(e['kind']=='step' and e['done']==1 for e in events))
                stop.clear(); events.clear()
                train.main(stop,quality_gate=True,report=report)
                self.assertEqual((ckpt/'latest.pt').read_bytes(),original)
                candidate=torch.load(ckpt/'interrupted.pt',map_location='cpu',weights_only=True)
                self.assertEqual(candidate['iteration'],3)
    def test_periodic_candidate_survives_unexpected_failure(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); data=root/'data'; ckpt=root/'checkpoints'; data.mkdir()
            (data/'a.txt').write_text(' '.join(str(i)+' пример текста' for i in range(500)),encoding='utf-8')
            cfg=dict(seed=1,batch_size=1,block_size=8,max_iters=2,eval_interval=100,learning_rate=.001,eval_iters=1,n_embd=16,n_head=2,n_layer=1,dropout=0,device='cpu',cpu_threads=1,ram_limit_gb=0,adaptive_resources=False,recovery_interval=1)
            (root/'config.json').write_text(json.dumps(cfg))
            with patch.multiple(train,ROOT=root,DATA=data,CKPT=ckpt):
                train.main(); original=(ckpt/'latest.pt').read_bytes()
                def report(event):
                    if event['kind']=='step' and event['done']==2: raise RuntimeError('simulated crash')
                with self.assertRaisesRegex(RuntimeError,'simulated crash'):
                    train.main(quality_gate=True,report=report)
                self.assertEqual((ckpt/'latest.pt').read_bytes(),original)
                self.assertEqual(torch.load(ckpt/'interrupted.pt',weights_only=True)['iteration'],3)
    def test_already_stopped_does_not_read_config(self):
        stop=threading.Event();stop.set()
        self.assertIn('Остановлено',train.main(stop))
