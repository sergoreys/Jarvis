"""Hardware probes and optional wheel installation (source/build environment only)."""
import json, sys, subprocess, time

def probe():
    import torch
    result={'PyTorch':torch.__version__, 'CUDA build':str(torch.version.cuda), 'CUDA':torch.cuda.is_available(), 'GPU':'CPU', 'SDPA':False,'Flash Attention 2':False,'FAISS':False,'torch.compile':hasattr(torch,'compile')}
    device='cuda' if result['CUDA'] else 'cpu'
    if device=='cuda':
        result['GPU']=torch.cuda.get_device_name(); result['VRAM GiB']=round(torch.cuda.get_device_properties(0).total_memory/2**30,2)
    try:
        q=torch.randn(1,4,96,24,device=device,dtype=torch.float16 if device=='cuda' else torch.float32,requires_grad=True)
        torch.nn.functional.scaled_dot_product_attention(q,q,q,is_causal=True).sum().backward(); result['SDPA']=True
    except Exception as e: result['SDPA error']=str(e)
    if device=='cuda':
        try:
            from flash_attn import flash_attn_func
            x=torch.randn(1,96,4,24,device=device,dtype=torch.float16,requires_grad=True)
            flash_attn_func(x,x,x,causal=True).sum().backward(); torch.cuda.synchronize(); result['Flash Attention 2']=True
        except Exception as e: result['Flash error']=str(e)
    try:
        import faiss, numpy as np
        a=np.ones((1,8),dtype='float32'); idx=faiss.IndexFlatIP(8); idx.add(a); idx.search(a,1); result['FAISS']=True
    except Exception as e: result['FAISS error']=str(e)
    return result

def install_optional():
    if getattr(sys,'frozen',False): raise RuntimeError('Run BUILD_INSTALLER.bat to install optional packages')
    import torch
    packages=['faiss-cpu']
    if torch.cuda.is_available() and torch.cuda.get_device_capability()[0]>=8: packages.append('flash-attn')
    import importlib.util
    for package in packages:
        module = {'faiss-cpu':'faiss','flash-attn':'flash_attn'}[package]
        if importlib.util.find_spec(module) is not None:
            print(package, 'already present', flush=True)
            continue
        try:
            p=subprocess.run([sys.executable,'-m','pip','install','--only-binary=:all:','--no-deps','--index-url','https://pypi.org/simple','--retries','1','--timeout','20',package],timeout=180)
            print(package, 'exit',p.returncode,flush=True)
        except (OSError,subprocess.TimeoutExpired) as e: print(package,e,flush=True)

def dialog(app):
    import tkinter as tk
    from tkinter import messagebox
    import threading
    from .gui import CONFIG_PATH
    if app.training or app.chat_busy: return
    win=tk.Toplevel(app.root); win.title('Аппаратное ускорение'); win.configure(bg='#171819')
    out=tk.Text(win,width=72,height=22,bg='#202122',fg='#eef2f8',wrap='word'); out.pack(fill='both',expand=True)
    out.insert('end','Проверка оборудования…\n'); state={}
    def worker():
        try: state['result']=probe()
        except Exception as e: state['result']={'Ошибка':str(e)}
    def poll():
        if not win.winfo_exists(): return
        if 'result' not in state: win.after(200,poll); return
        out.delete('1.0','end'); out.insert('end',json.dumps(state['result'],ensure_ascii=False,indent=2)); out.insert('end','\nДля установки недостающих пакетов повторно запустите BUILD_INSTALLER.bat. torch.compile: наличие API не гарантирует работу компилятора.')
        apply.config(state='normal')
    def save():
        if app.training or app.chat_busy: return
        cfg=json.loads(CONFIG_PATH.read_text(encoding='utf-8')); cfg['flash_attention']=state['result'].get('Flash Attention 2') is True; cfg['adaptive_resources']=True
        CONFIG_PATH.write_text(json.dumps(cfg,indent=2),encoding='utf-8'); messagebox.showinfo('NEXUS','Настройки сохранены. Применятся при следующем обучении.',parent=win)
    apply=tk.Button(win,text='Применить проверенные ускорители',command=save,state='disabled'); apply.pack(pady=8)
    threading.Thread(target=worker,daemon=True).start(); win.after(200,poll)

if __name__=='__main__':
    if '--install' in sys.argv: install_optional()
    print(json.dumps(probe(),ensure_ascii=False,indent=2))
