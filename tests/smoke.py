import json, tempfile, threading
from pathlib import Path
import torch
from nexus import train
from nexus.model import TinyGPT
from nexus.tokenizer import restore
with tempfile.TemporaryDirectory() as d:
    train.ROOT = Path(d); train.DATA = train.ROOT/'data'; train.CKPT = train.ROOT/'checkpoints'; train.DATA.mkdir()
    cfg = dict(seed=1,batch_size=2,block_size=8,max_iters=2,eval_interval=1,learning_rate=.001,eval_iters=1,n_embd=16,n_head=2,n_layer=1,dropout=.1,device='cpu')
    (train.ROOT/'config.json').write_text(json.dumps(cfg))
    train.main(); cfg['max_iters']=1; (train.ROOT/'config.json').write_text(json.dumps(cfg)); train.main()
    event=threading.Event(); event.set(); train.main(event)
    state=torch.load(train.CKPT/'latest.pt',weights_only=True); assert state['iteration']==3
    tok=restore(state['chars']); model=TinyGPT(tok.vocab_size,state['config']); model.load_state_dict(state['model']); model.eval(); assert model.generate(torch.tensor([[0]]),3).shape==(1,4)
print('PASS')
