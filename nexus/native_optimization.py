"""Opt-in CPU inference and native low-rank adaptation primitives."""
import copy
import torch
from torch import nn

class LoRALinear(nn.Module):
    def __init__(self, base, rank=4, alpha=8):
        super().__init__(); self.base=base; self.base.requires_grad_(False)
        self.a=nn.Parameter(base.weight.new_empty(rank,base.in_features)); self.b=nn.Parameter(base.weight.new_zeros(base.out_features,rank)); self.scale=alpha/rank
        nn.init.kaiming_uniform_(self.a,a=5**.5)
    def forward(self,x):
        return self.base(x)+torch.nn.functional.linear(torch.nn.functional.linear(x,self.a),self.b)*self.scale

def attach_lora(model,rank=4):
    from .transformer_v2 import TransformerV2
    if not isinstance(model,TransformerV2) or not 1<=rank<=64: raise ValueError('Transformer V2 and rank 1–64 required')
    if any(isinstance(m,LoRALinear) for m in model.modules()): raise ValueError('Already adapted')
    model.requires_grad_(False)
    for block in model.blocks:
        for name in ('q','v'):
            setattr(block.a,name,LoRALinear(getattr(block.a,name),rank))
    return model

def merge_lora(model):
    for block in model.blocks:
        for name in ('q','v'):
            layer=getattr(block.a,name)
            if isinstance(layer,LoRALinear):
                with torch.no_grad(): layer.base.weight.add_((layer.b@layer.a)*layer.scale)
                setattr(block.a,name,layer.base)
    model.requires_grad_(True)
    return model

def int8_cpu(model):
    """Quantize only block linears; keep tied embedding/output intact."""
    result=copy.deepcopy(model).cpu().eval()
    result.blocks=torch.ao.quantization.quantize_dynamic(result.blocks,{nn.Linear},dtype=torch.qint8,inplace=True)
    return result

class Int4Linear(nn.Module):
    """Packed signed four-bit weights; dequantizes per call (CPU prototype)."""
    def __init__(self, base):
        super().__init__()
        w=base.weight.detach().float().cpu(); self.in_features=w.shape[1]
        scale=w.abs().amax(dim=1,keepdim=True).clamp_min(1e-8)/7
        q=(w/scale).round().clamp(-7,7).to(torch.int16)+8
        if q.shape[1]%2:q=torch.nn.functional.pad(q,(0,1),value=8)
        self.register_buffer('packed',(q[:,::2] | (q[:,1::2]<<4)).to(torch.uint8))
        self.register_buffer('scale',scale)
        self.register_buffer('bias',None if base.bias is None else base.bias.detach().float().cpu())
    def forward(self,x):
        q=torch.stack((self.packed & 15,self.packed >> 4),dim=-1).flatten(1)[:,:self.in_features]
        w=(q.float()-8)*self.scale
        return torch.nn.functional.linear(x,w.to(x.dtype),None if self.bias is None else self.bias.to(x.dtype))

def int4_cpu(model):
    result=copy.deepcopy(model).cpu().eval()
    def replace(module):
        for name,child in list(module.named_children()):
            if isinstance(child,nn.Linear):setattr(module,name,Int4Linear(child))
            else:replace(child)
    replace(result.blocks)
    return result


def canonical_state(model):
    """Export merged weights without modifying the live adapter or optimizer."""
    state=dict(model.state_dict()); adapted=False
    for name,layer in model.named_modules():
        if isinstance(layer,LoRALinear):
            adapted=True; prefix=name+'.'
            with torch.no_grad(): state[prefix+'weight']=layer.base.weight.detach()+(layer.b@layer.a)*layer.scale
            if layer.base.bias is not None: state[prefix+'bias']=layer.base.bias.detach()
            for k in list(state):
                if k.startswith(prefix+'base.') or k in (prefix+'a',prefix+'b'):del state[k]
    return state,adapted
