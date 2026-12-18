import torch
from nexus.model import create_model,TinyGPT
from nexus.transformer_v2 import TransformerV2

def cfg():return dict(n_embd=32,n_head=4,n_layer=2,block_size=12,dropout=0.,model_arch='transformer_v2')
def test_cache():
    torch.manual_seed(1); m=create_model(64,cfg()).eval(); x=torch.randint(64,(2,8)); full=m(x)[0]; a,c=m.hidden_cached(x[:,:5]); b,c=m.hidden_cached(x[:,5:],c); torch.testing.assert_close(m.lm_head(b),full[:,5:],atol=1e-6,rtol=1e-5)
def test_train():
    m=create_model(64,cfg()); x=torch.randint(64,(2,8)); old=m.token_embedding.weight.detach().clone(); opt=torch.optim.AdamW(m.parameters()); loss=m(x,x)[1]; loss.backward(); opt.step(); assert not torch.equal(old,m.token_embedding.weight); assert torch.isfinite(loss)
def test_generate():
    m=create_model(64,cfg()).eval(); x=torch.randint(64,(1,10)); assert m.generate(x,5).shape==(1,15)
def test_legacy():
    c=cfg(); del c['model_arch']; assert isinstance(create_model(64,c),TinyGPT)
def test_roundtrip():
    m=create_model(64,cfg()).eval(); n=create_model(64,cfg()).eval(); n.load_state_dict(m.state_dict()); x=torch.randint(64,(1,8)); torch.testing.assert_close(m(x)[0],n(x)[0])
