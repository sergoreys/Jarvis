"""Conservative hardware profiles; never replace existing model architecture."""
import os, time, platform, json
import psutil
import torch

def profile(name='balanced', total=None, threads=None, cuda=None):
    total=psutil.virtual_memory().total/2**30 if total is None else total
    threads=(os.cpu_count() or 1) if threads is None else threads
    cuda=torch.cuda.is_available() if cuda is None else cuda
    fraction,duty,mem={'eco':(.25,40,.25),'balanced':(.5,70,.4),'max':(.85,95,.65)}[name]
    ram=max(1,min(int(total*mem),int(total)-1))
    return dict(device='auto',cpu_threads=max(1,int(threads*fraction)),ram_limit_gb=ram,gpu_memory_percent={'eco':30,'balanced':70,'max':90}[name],training_duty_percent=duty,batch_size=2 if total<12 else 4,gradient_accumulation=4,adaptive_resources=True,adaptive_batch=True,adaptive_lr=True,early_stopping=True,flash_attention=bool(cuda),compile_model=False,hardware_profile=name)

def architecture(total=None):
    total=psutil.virtual_memory().total/2**30 if total is None else total
    return dict(block_size=128 if total<6 else 256,n_embd=128 if total<6 else 256,n_head=4,n_layer=2 if total<6 else 4)

def benchmark():
    from .hardware import probe
    report=probe(); x=torch.randn(256,256); start=time.perf_counter()
    with torch.no_grad():
        for _ in range(20): x@x
    report.update({'Процессор':platform.processor() or platform.machine(),'Потоки':os.cpu_count(),'ОЗУ, ГБ':round(psutil.virtual_memory().total/2**30,2),'Тест CPU, мс':round((time.perf_counter()-start)*1000/20,2)})
    try:
        import torch_directml
        d=torch_directml.device(); report['DirectML (эксперимент)']=str((torch.ones(2).to(d)+1).cpu().tolist())
    except Exception as e: report['DirectML (эксперимент)']='Недоступен: '+str(e)
    return report
