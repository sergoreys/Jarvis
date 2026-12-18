"""Native decoder-only Transformer. No external inference service."""
import torch
from torch import nn
from torch.nn import functional as F

class RMSNorm(nn.Module):
    def __init__(self,d):
        super().__init__(); self.weight=nn.Parameter(torch.ones(d))
    def forward(self,x):
        return (x.float()*torch.rsqrt(x.float().square().mean(-1,keepdim=True)+1e-6)).to(x.dtype)*self.weight.to(x.dtype)

class Attention(nn.Module):
    def __init__(self,d,h,kv,drop):
        super().__init__(); self.h=h; self.kv=kv; self.dim=d//h; self.drop=drop
        self.q=nn.Linear(d,d,bias=False); self.k=nn.Linear(d,kv*self.dim,bias=False); self.v=nn.Linear(d,kv*self.dim,bias=False); self.o=nn.Linear(d,d,bias=False)
        self.register_buffer('freq',10000**(-torch.arange(0,self.dim,2).float()/self.dim),persistent=False)
    def rotate(self,x,offset):
        a=torch.arange(offset,offset+x.size(-2),device=x.device).float()[:,None]*self.freq.float()[None,:]
        c,s=a.cos().to(x.dtype),a.sin().to(x.dtype); u,v=x[...,::2],x[...,1::2]
        return torch.stack((u*c-v*s,u*s+v*c),-1).flatten(-2)
    def forward(self,x,past=None):
        b,t,d=x.shape; offset=0 if past is None else past[0].size(-2)
        def shape(z,h):return z.reshape(b,t,h,self.dim).transpose(1,2)
        q=self.rotate(shape(self.q(x),self.h),offset); k=self.rotate(shape(self.k(x),self.kv),offset); v=shape(self.v(x),self.kv)
        if past is not None:k=torch.cat((past[0],k),-2); v=torch.cat((past[1],v),-2)
        mask=None if offset==0 or t==1 else torch.arange(k.size(-2),device=x.device)[None,:]<=torch.arange(offset,offset+t,device=x.device)[:,None]
        y=F.scaled_dot_product_attention(q,k.repeat_interleave(self.h//self.kv,1),v.repeat_interleave(self.h//self.kv,1),attn_mask=mask,is_causal=offset==0,dropout_p=self.drop if self.training else 0.)
        return self.o(y.transpose(1,2).reshape(b,t,d)),(k,v)

class Block(nn.Module):
    def __init__(self,d,h,kv,drop):
        super().__init__(); self.a=Attention(d,h,kv,drop); self.n1=RMSNorm(d); self.n2=RMSNorm(d); f=((8*d//3+15)//16)*16
        self.g=nn.Linear(d,f,bias=False); self.u=nn.Linear(d,f,bias=False); self.down=nn.Linear(f,d,bias=False); self.drop=nn.Dropout(drop)
    def forward(self,x,past=None):
        a,cache=self.a(self.n1(x),past); x=x+self.drop(a); z=self.n2(x); return x+self.drop(self.down(F.silu(self.g(z))*self.u(z))),cache

class TransformerV2(nn.Module):
    def __init__(self,vocab_size,config):
        super().__init__(); d=config['n_embd']; h=config['n_head']; kv=config.get('n_kv_head',max(1,h//2)); self.block_size=config['block_size']
        if min(d,h,kv,self.block_size,config['n_layer'])<1 or d%h or h%kv or (d//h)%2:raise ValueError('Invalid Transformer V2 dimensions')
        self.token_embedding=nn.Embedding(vocab_size,d); self.blocks=nn.ModuleList(Block(d,h,kv,config['dropout']) for _ in range(config['n_layer'])); self.ln_f=RMSNorm(d); self.lm_head=nn.Linear(d,vocab_size,bias=False); self.lm_head.weight=self.token_embedding.weight
        nn.init.normal_(self.token_embedding.weight,std=.02)
        for m in self.blocks.modules():
            if isinstance(m,nn.Linear):nn.init.normal_(m.weight,std=.02)
    def hidden_cached(self,idx,past=None):
        if idx.size(1)+(0 if past is None else past[0][0].size(-2))>self.block_size:raise ValueError('Context limit exceeded')
        x=self.token_embedding(idx); caches=[]
        for i,block in enumerate(self.blocks):x,c=block(x,None if past is None else past[i]); caches.append(c)
        return self.ln_f(x),caches
    def hidden(self,idx):return self.hidden_cached(idx)[0]
    def forward(self,idx,targets=None):
        logits=self.lm_head(self.hidden(idx)); return logits,None if targets is None else F.cross_entropy(logits.flatten(0,1),targets.reshape(-1))
    def last_logits(self,idx):return self.lm_head(self.hidden(idx)[:,-1])
    @torch.no_grad()
    def generate(self,idx,max_new_tokens,temperature=.9,top_k=30):
        if idx.size(1)==0:raise ValueError('Empty context')
        if max_new_tokens<=0:return idx
        past=None; out=idx
        for _ in range(max_new_tokens):
            if past is None or past[0][0].size(-2)>=self.block_size: x=out[:,-self.block_size:]; past=None
            else:x=out[:,-1:]
            hidden,past=self.hidden_cached(x,past); logits=self.lm_head(hidden[:,-1])/max(temperature,1e-4)
            if top_k:
                values=logits.topk(min(top_k,logits.size(-1))).values; logits=logits.masked_fill(logits<values[:,-1:],float('-inf'))
            out=torch.cat((out,torch.multinomial(logits.softmax(-1),1)),1)
        return out
