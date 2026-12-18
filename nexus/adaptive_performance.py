"""Conservative runtime resource checks and retry helpers."""
def memory_snapshot():
    import psutil
    result={'ram_free':psutil.virtual_memory().available,'vram_free':0,'gpu':None}
    try:
        import torch
        if torch.cuda.is_available():
            result['vram_free'],result['vram_total']=torch.cuda.mem_get_info()
            result['gpu']=torch.cuda.get_device_name()
    except (ImportError,RuntimeError,OSError): pass
    return result

def fits_model(size,ram,vram):
    # Conservative heuristic: weights plus runtime overhead and host reserve.
    return size>0 and ram>=2**30 and (ram-2**30+vram)>=size*1.5

def reduced_batch(size):
    return max(1,int(size)//2)

def gain_per_hour(before,after,total,seconds):
    return (after-before)*100/total*3600/seconds if total>0 and seconds>0 else None


def context_budget(messages):
    """Conservative text-size proxy, not a tokenizer. Preserve 8192 for long prompts."""
    chars=sum(len(str(m.get('content',''))) for m in messages)
    if chars<=1200:return 4096
    return 8192
