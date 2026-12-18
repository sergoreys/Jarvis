"""Read-only release diagnostics; no training or model downloads."""
import argparse, importlib, json, platform, sys, time, urllib.request
from pathlib import Path


def probe(name, fn):
    try:
        return dict(name=name, status='pass', detail=fn())
    except Exception as exc:
        return dict(name=name, status='fail', detail=f'{type(exc).__name__}: {exc}')


def ollama():
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open('http://127.0.0.1:11434/api/tags', timeout=4) as r:
        models=json.load(r)['models']
    if not models: raise RuntimeError('No installed teacher models')
    return {'models':[m['name'] for m in models]}


def microphone():
    import sounddevice as sd
    device=sd.query_devices(kind='input')
    rate=int(device['default_samplerate'])
    with sd.InputStream(samplerate=rate, channels=1) as stream:
        data, overflow=stream.read(max(1,rate//4))
    return {'device':device['name'],'frames':len(data),'overflow':bool(overflow),'peak':float(abs(data).max())}


def benchmark():
    import torch, psutil
    from nexus.model import create_model
    torch.set_num_threads(min(4,torch.get_num_threads()))
    model=create_model(64,dict(n_embd=32,n_head=4,n_layer=2,block_size=32,dropout=0.,model_arch='transformer_v2')).eval()
    x=torch.ones((1,4),dtype=torch.long)
    process=psutil.Process(); start=time.perf_counter()
    with torch.inference_mode(): y=model.generate(x,16)
    elapsed=time.perf_counter()-start
    if y.shape!=(1,20): raise RuntimeError('Unexpected generation shape')
    return {'synthetic_model':True,'tokens_per_second':16/max(elapsed,1e-9),'rss_mb':process.memory_info().rss/1048576,'available_ram_mb':psutil.virtual_memory().available/1048576}


def main():
    p=argparse.ArgumentParser(); p.add_argument('--audio',action='store_true'); p.add_argument('--output',default='STABILITY_REPORT.json'); args=p.parse_args()
    results=[probe('import '+m,lambda m=m: str(getattr(importlib.import_module(m),'__version__','available'))) for m in ('torch','PySide6','psutil','sounddevice','vosk')]
    results.extend([probe('native synthetic generation',benchmark),probe('Ollama installed models',ollama)])
    results.append(probe('microphone capture',microphone) if args.audio else dict(name='microphone capture',status='skipped',detail='Use --audio to test capture; no audio is saved'))
    for name in ('Windows GUI interaction','Windows installer execution','real checkpoint generation','long-running teacher training','voice conversation'):
        results.append(dict(name=name,status='manual',detail='Not verified by this diagnostic'))
    report=dict(platform=platform.platform(),python=sys.version.split()[0],checks=results,stable=False)
    Path(args.output).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    for r in results: print(r['status'].upper(),r['name'])
    return int(any(r['status']=='fail' for r in results))

if __name__=='__main__': sys.exit(main())
