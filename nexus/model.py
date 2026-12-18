import torch
import torch.nn as nn
from torch.nn import functional as F

class Head(nn.Module):
    def __init__(self, head_size, n_embd, block_size, dropout):
        super().__init__()
        self.key = nn.Linear(n_embd, head_size, bias=False)
        self.query = nn.Linear(n_embd, head_size, bias=False)
        self.value = nn.Linear(n_embd, head_size, bias=False)
        self.register_buffer("tril", torch.tril(torch.ones(block_size, block_size)))
        self.dropout = nn.Dropout(dropout)

    def forward(self, x):
        B, T, C = x.shape
        k, q = self.key(x), self.query(x)
        attended = F.scaled_dot_product_attention(q, k, self.value(x), is_causal=True,
            dropout_p=self.dropout.p if self.training else 0.0)
        return self.dropout(attended)


class MultiHeadAttention(nn.Module):
    def __init__(self, n_head, head_size, n_embd, block_size, dropout):
        super().__init__()
        self.heads = nn.ModuleList([
            Head(head_size, n_embd, block_size, dropout) for _ in range(n_head)
        ])
        self.proj = nn.Linear(n_embd, n_embd)
        self.dropout = nn.Dropout(dropout)

    def forward(self, x):
        from .performance import attention
        # One projection per Q/K/V instead of one per head; checkpoint keys unchanged.
        b,t,_=x.shape
        q,k,v = (F.linear(x,torch.cat([getattr(h,name).weight for h in self.heads],dim=0)).reshape(b,t,len(self.heads),-1).transpose(1,2) for name in ('query','key','value'))
        a=attention(q,k,v,self.heads[0].dropout.p if self.training else 0.0,getattr(self,'external_flash',False))
        a=a.transpose(1,2).reshape(b,t,-1)
        a=F.dropout(a,p=self.heads[0].dropout.p,training=self.training)
        return self.dropout(self.proj(a))

class FeedForward(nn.Module):
    def __init__(self, n_embd, dropout):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(n_embd, 4 * n_embd), nn.ReLU(),
            nn.Linear(4 * n_embd, n_embd), nn.Dropout(dropout)
        )

    def forward(self, x):
        return self.net(x)

class Block(nn.Module):
    def __init__(self, n_embd, n_head, block_size, dropout):
        super().__init__()
        head_size = n_embd // n_head
        self.sa = MultiHeadAttention(n_head, head_size, n_embd, block_size, dropout)
        self.ffwd = FeedForward(n_embd, dropout)
        self.ln1, self.ln2 = nn.LayerNorm(n_embd), nn.LayerNorm(n_embd)

    def forward(self, x):
        x = x + self.sa(self.ln1(x))
        x = x + self.ffwd(self.ln2(x))
        return x

class TinyGPT(nn.Module):
    def __init__(self, vocab_size, config):
        super().__init__()
        n_embd = config["n_embd"]
        self.block_size = config["block_size"]
        self.token_embedding = nn.Embedding(vocab_size, n_embd)
        self.position_embedding = nn.Embedding(self.block_size, n_embd)
        self.blocks = nn.Sequential(*[
            Block(n_embd, config["n_head"], self.block_size, config["dropout"])
            for _ in range(config["n_layer"])
        ])
        self.ln_f = nn.LayerNorm(n_embd)
        self.lm_head = nn.Linear(n_embd, vocab_size)
        self.apply(self._init_weights)

    def _init_weights(self, module):
        if isinstance(module, nn.Linear):
            torch.nn.init.normal_(module.weight, mean=0.0, std=0.02)
            if module.bias is not None:
                torch.nn.init.zeros_(module.bias)
        elif isinstance(module, nn.Embedding):
            torch.nn.init.normal_(module.weight, mean=0.0, std=0.02)

    def hidden(self, idx):
        tok=self.token_embedding(idx)
        pos=self.position_embedding(torch.arange(idx.shape[1],device=idx.device))
        return self.ln_f(self.blocks(tok+pos))

    def forward(self, idx, targets=None):
        B,T=idx.shape
        logits=self.lm_head(self.hidden(idx))
        loss=None
        if targets is not None:
            loss=F.cross_entropy(logits.reshape(B*T,-1),targets.reshape(B*T))
        return logits,loss

    def last_logits(self,idx):
        # Causal generation only consumes the final token's vocabulary scores.
        return self.lm_head(self.hidden(idx)[:,-1,:])

    @torch.no_grad()
    def generate(self, idx, max_new_tokens, temperature=0.9, top_k=30):
        if max_new_tokens<=0:return idx
        start=idx.shape[1]
        if start<1:raise ValueError('Пустой контекст')
        out=idx.new_empty((idx.shape[0],start+max_new_tokens));out[:,:start]=idx
        for step in range(max_new_tokens):
            end=start+step
            idx_cond=out[:,max(0,end-self.block_size):end]
            logits=self.last_logits(idx_cond)/max(temperature,1e-4)
            if top_k:
                values, _ = torch.topk(logits, min(top_k, logits.size(-1)))
                logits[logits < values[:, [-1]]] = -float("inf")
            probs = F.softmax(logits, dim=-1)
            next_id = torch.multinomial(probs, num_samples=1)
            out[:,end:end+1]=next_id
        return out

from .transformer_v2 import TransformerV2

def create_model(vocab_size,config):
    kind=config.get('model_arch','tinygpt_v1')
    if kind=='transformer_v2':return TransformerV2(vocab_size,config)
    if kind=='tinygpt_v1':return TinyGPT(vocab_size,config)
    raise ValueError('Unknown model architecture: '+str(kind))
