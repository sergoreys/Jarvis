import torch
from nexus.native_optimization import attach_lora,canonical_state
from nexus.transformer_v2 import TransformerV2
from nexus.evidence_quotes import verified_hosts
from nexus.replay_learning import examples

def test_export():
    cfg=dict(n_embd=16,n_head=2,n_layer=1,block_size=8,dropout=0.)
    m=attach_lora(TransformerV2(32,cfg),2); x=torch.tensor([[1,2,3]])
    opt=torch.optim.AdamW(filter(lambda p:p.requires_grad,m.parameters())); m(x,x)[1].backward();opt.step()
    state,adapted=canonical_state(m); plain=TransformerV2(32,cfg);plain.load_state_dict(state)
    assert adapted and torch.allclose(m(x)[0],plain(x)[0],atol=1e-6)
    assert m.blocks[0].a.q.b.requires_grad

def test_quotes():
    q='This is a sufficiently long exact quotation.'; s=[dict(url='https://a.test',text=q),dict(url='https://b.test',text=q)]
    assert len(verified_hosts(s,[dict(url=x['url'],quote=q) for x in s]))==2
    assert not verified_hosts(s,[dict(url=s[0]['url'],quote='invented')])

def test_replay(tmp_path):
    from nexus.cognitive_memory import store,approve,review_rows
    r=dict(question='question',answer='answer',verdict='supported',sources=[dict(url='https://a.test'),dict(url='https://b.test')]);store(tmp_path,r)
    assert not examples(tmp_path);approve(tmp_path,review_rows(tmp_path)[0][0]);assert 'answer' in examples(tmp_path)[0]
    store(tmp_path,dict(r,answer='different'));assert not examples(tmp_path)
