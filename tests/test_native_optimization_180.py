import torch
from nexus.transformer_v2 import TransformerV2
from nexus.native_optimization import attach_lora,merge_lora,int8_cpu

def test_lora():
    m=TransformerV2(32,dict(n_embd=16,n_head=2,n_layer=1,block_size=8,dropout=0.)); x=torch.tensor([[1,2,3]])
    before=m(x)[0].detach(); attach_lora(m,2); assert torch.allclose(before,m(x)[0]); loss=m(x,x)[1]; loss.backward(); assert m.blocks[0].a.q.b.grad is not None
    with torch.no_grad():m.blocks[0].a.q.b.add_(.1)
    after=m(x)[0].detach(); merge_lora(m); assert torch.allclose(after,m(x)[0],atol=1e-6)

def test_int8():
    m=TransformerV2(32,dict(n_embd=16,n_head=2,n_layer=1,block_size=8,dropout=0.)); q=int8_cpu(m); assert q(torch.tensor([[1,2]]))[0].shape==(1,2,32)
    assert q.token_embedding.weight is q.lm_head.weight

def test_review(tmp_path):
    from nexus.cognitive_memory import store,review_rows,approve,approved_context
    r=dict(question='Что такое тест?',answer='Проверка',verdict='supported',sources=[{'url':'https://a.example'},{'url':'https://b.example'}]); store(tmp_path,r)
    assert not approved_context(tmp_path,r['question']); approve(tmp_path,review_rows(tmp_path)[0][0]); assert approved_context(tmp_path,r['question'])[0][0]=='Проверка'
    store(tmp_path,dict(r,answer='Другое')); assert not approved_context(tmp_path,r['question'])
