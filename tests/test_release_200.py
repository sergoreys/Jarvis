import torch
from nexus.native_optimization import Int4Linear,int4_cpu
from nexus.transformer_v2 import TransformerV2
from nexus.cognitive_memory import store,approve,review_rows,related_context

def test_packed():
    base=torch.nn.Linear(17,8); q=Int4Linear(base); x=torch.randn(3,17)
    assert q.packed.numel()==8*9
    assert (q(x)-base(x)).abs().mean()<.2

def test_model():
    m=TransformerV2(32,dict(n_embd=16,n_head=2,n_layer=1,block_size=8,dropout=0.)); q=int4_cpu(m)
    assert torch.isfinite(q(torch.tensor([[1,2]]))[0]).all()
    assert q.token_embedding.weight is q.lm_head.weight

def test_related(tmp_path):
    r=dict(question='Как работает асинхронное программирование Python',answer='Ответ',verdict='supported',sources=[{'url':'https://a.example'},{'url':'https://b.example'}]);store(tmp_path,r)
    q='Объясни асинхронное программирование Python'
    assert not related_context(tmp_path,q)
    approve(tmp_path,review_rows(tmp_path)[0][0]);assert related_context(tmp_path,q)[0][0]=='Ответ'
    store(tmp_path,dict(r,answer='Иное'));assert not related_context(tmp_path,q)
