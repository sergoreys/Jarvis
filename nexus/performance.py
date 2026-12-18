"""Optional accelerators; preserve original checkpoint parameter names."""
import os, json

def attention(q,k,v,dropout,external=False):
    from torch.nn.functional import scaled_dot_product_attention
    if external and q.is_cuda and q.dtype in (__import__('torch').float16,__import__('torch').bfloat16):
        try:
            from flash_attn import flash_attn_func
            return flash_attn_func(q.transpose(1,2).contiguous(),k.transpose(1,2).contiguous(),v.transpose(1,2).contiguous(),dropout_p=dropout,causal=True).transpose(1,2)
        except (ImportError,RuntimeError,TypeError,OSError): pass
    return scaled_dot_product_attention(q,k,v,is_causal=True,dropout_p=dropout)

def configure(model,cfg):
    from .model import MultiHeadAttention
    for m in model.modules():
        if isinstance(m,MultiHeadAttention): m.external_flash=bool(cfg.get('flash_attention',False))
    if cfg.get('compile_model',False):
        import shutil
        if os.name=='nt' and not shutil.which('cl'):
            print('Компиляция отключена: нет компилятора C++. Обычное обучение продолжается.')
            return model
        import torch
        try:
            compiled=torch.compile(model)
            # Probe lazy compilation before training; retain original model for saving.
            import copy
            x=torch.zeros((1,model.block_size),dtype=torch.long,device=next(model.parameters()).device)
            with torch.no_grad(): compiled(x)
            print('torch.compile: включён')
            return compiled
        except Exception as e: print('torch.compile: обычный режим:',e)
    return model

def budget(cfg):
    import psutil
    n=int(cfg.get('cpu_threads',min(4,os.cpu_count() or 1)))
    if cfg.get('adaptive_resources',True):
        if psutil.cpu_percent(interval=None)>85: n=max(1,n//2)
        if psutil.virtual_memory().percent>85: n=max(1,n//2)
    return n

def dialog(app):
    from tkinter import messagebox
    from .gui import CONFIG_PATH
    if app.training or app.chat_busy: return
    cfg=json.loads(CONFIG_PATH.read_text(encoding='utf-8'))
    for key,label in [('compile_model','Экспериментальный torch.compile?'),('flash_attention','Использовать Flash Attention 2, если установлен?'),('adaptive_resources','Адаптивное уменьшение потоков CPU при высокой нагрузке?')]:
        cfg[key]=messagebox.askyesno('Производительность',label)
    CONFIG_PATH.write_text(json.dumps(cfg,indent=2),encoding='utf-8')
