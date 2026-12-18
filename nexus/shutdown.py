"""Release owned references only after workers have finished."""
import gc
import queue

def release_memory(owner):
    for name in ('model','tokenizer','store'):
        setattr(owner,name,None)
    owner.messages.clear()
    for name in ('q','auto_messages'):
        pending=getattr(owner,name)
        while True:
            try:pending.get_nowait()
            except queue.Empty:break
    gc.collect()
    import torch
    if torch.cuda.is_initialized():
        try:torch.cuda.empty_cache()
        except RuntimeError:pass
