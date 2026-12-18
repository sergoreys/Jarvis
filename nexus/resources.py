import os, time
import psutil

def ram_limit(cfg):
    import math
    v=float(cfg.get("ram_limit_gb",8))
    if not math.isfinite(v) or v<0: raise ValueError("Некорректный лимит ОЗУ: требуется неотрицательное число")
    return min(v, psutil.virtual_memory().total/2**30)

def check_ram(cfg):
    limit=ram_limit(cfg)
    if limit and psutil.Process().memory_info().rss > limit*2**30:
        raise MemoryError(f"Превышен мягкий лимит ОЗУ {limit:.2f} ГБ (RSS процесса)")

import torch

def validate(cfg):
    ram_limit(cfg)
    n=int(cfg.get('cpu_threads', min(4,os.cpu_count() or 1)))
    gpu=int(cfg.get('gpu_index',0)); mem=int(cfg.get('gpu_memory_percent',100)); duty=int(cfg.get('training_duty_percent',100))
    mode=cfg.get('device','cpu')
    if not 1<=n<=(os.cpu_count() or 1) or gpu<0 or not 1<=mem<=100 or not 1<=duty<=100 or mode not in ('auto','cpu','cuda'):
        raise ValueError('Недопустимые параметры ресурсов')
    return n,gpu,mem,duty,mode

def apply(cfg):
    n,gpu,mem,duty,mode=validate(cfg)
    torch.set_num_threads(n)
    if mode=='cpu' or (mode=='auto' and not torch.cuda.is_available()): return torch.device('cpu')
    if not torch.cuda.is_available() or gpu>=torch.cuda.device_count(): raise ValueError('Выбранная CUDA GPU недоступна')
    torch.cuda.set_per_process_memory_fraction(mem/100,gpu)
    return torch.device('cuda',gpu)

def throttle(start,cfg,event=None):
    duty=validate(cfg)[3]
    delay=max(0,(time.monotonic()-start)*(100/duty-1))
    if delay:
        if event is not None: event.wait(delay)
        else: time.sleep(delay)

def dialog(app):
    import tkinter as tk
    from tkinter import ttk,messagebox
    import json, psutil
    from .gui import CONFIG_PATH
    if app.training or app.chat_busy:
        messagebox.showinfo('Ресурсы','Сначала завершите обучение или генерацию.'); return
    cfg=json.loads(CONFIG_PATH.read_text(encoding='utf-8'))
    w=tk.Toplevel(app.root); w.title('Управление ресурсами'); w.transient(app.root); w.grab_set()
    gpu_names=[f'{i}: {torch.cuda.get_device_name(i)} ({torch.cuda.get_device_properties(i).total_memory/2**30:.1f} ГБ)' for i in range(torch.cuda.device_count())]
    tk.Label(w,text=f'CPU: {os.cpu_count()} потоков | RAM: {psutil.virtual_memory().total/2**30:.1f} ГБ\n'+('\n'.join(gpu_names) or 'CUDA GPU не обнаружена'),justify='left').grid(row=0,column=0,columnspan=2,padx=12,pady=10)
    fields=[('device','Устройство','cpu'),('cpu_threads','Потоки CPU',min(4,os.cpu_count() or 1)),('gpu_index','Номер CUDA GPU',0),('gpu_memory_percent','Лимит аллокатора CUDA, %',100),('training_duty_percent','Интенсивность обучения, %',100),('ram_limit_gb','Лимит ОЗУ, ГБ (0 = без лимита)',0)]
    vs={}
    for i,(key,label,default) in enumerate(fields,1):
        tk.Label(w,text=label).grid(row=i,column=0,sticky='w',padx=12,pady=5)
        v=tk.StringVar(value=str(cfg.get(key,default))); vs[key]=v
        widget=ttk.Combobox(w,textvariable=v,values=['auto','cpu','cuda'],state='readonly') if key=='device' else ttk.Entry(w,textvariable=v)
        widget.grid(row=i,column=1,padx=12,pady=5)
    tk.Label(w,text='CPU: число потоков, не процент загрузки.\nИнтенсивность: паузы между шагами обучения.\nОЗУ: мягкий лимит RSS процесса.',justify='left').grid(row=7,column=0,columnspan=2,pady=8)
    def save():
        try:
            if app.training or app.chat_busy: raise ValueError('Завершите текущую операцию')
            new=json.loads(CONFIG_PATH.read_text(encoding='utf-8'))
            new.update({k:v.get() if k=='device' else float(v.get()) if k=='ram_limit_gb' else int(v.get()) for k,v in vs.items()}); validate(new)
            if new['device']=='cuda' and new['gpu_index']>=torch.cuda.device_count(): raise ValueError('CUDA GPU недоступна')
            tmp=CONFIG_PATH.with_suffix('.tmp'); tmp.write_text(json.dumps(new,ensure_ascii=False,indent=2),encoding='utf-8'); os.replace(tmp,CONFIG_PATH)
            app.model=None; w.destroy()
        except Exception as e: messagebox.showerror('Ошибка',str(e),parent=w)
    ttk.Button(w,text='Сохранить',command=save).grid(row=8,column=0,columnspan=2,pady=12)

def wait_for_memory(cfg,event=None):
    """Pause on system pressure; own RSS over limit is handled by check_ram."""
    if not cfg.get('adaptive_resources',True): return True
    announced=False
    while psutil.virtual_memory().available < 512*2**20:
        if not announced: print('Пауза: системе не хватает свободной оперативной памяти'); announced=True
        if event is not None:
            if event.wait(2): return False
        else: time.sleep(2)
    if announced: print('Свободная память восстановлена; продолжаем')
    return True
