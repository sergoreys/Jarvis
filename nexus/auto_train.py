"""Bounded autonomous collection from Russian Wikipedia (CC BY-SA)."""
import json,time,datetime,threading,hashlib,os,sys,re
from urllib.request import Request,urlopen
from urllib.parse import urlencode
from pathlib import Path
DEFAULT=dict(parallel=True,minutes=5,topics='Общие знания, русский язык, программирование, математика, логика',enabled=False,web=True,learn=True,gaps=True,quality=True,backup=True,corrections=True,night=True,startup=True,cpu=50,gpu=70,ram=8)

def in_window(now, start, end):
    return start <= now < end if start <= end else now >= start or now < end

def collect(topic, directory, store):
    def api(**kw):
        url='https://ru.wikipedia.org/w/api.php?'+urlencode(dict(format='json',**kw))
        with urlopen(Request(url,headers={'User-Agent':'NexusAIStudio/4.4 (local educational application)'}),timeout=15) as r: return json.loads(r.read(1500000))
    hits=api(action='query',list='search',srsearch=topic,srlimit=5)['query']['search']
    count=0
    for hit in hits:
        pid=hit['pageid']; target=directory/f'auto_wiki_{pid}.txt'
        if target.exists(): continue
        p=api(action='query',prop='extracts|info',inprop='url',explaintext=1,exchars=18000,pageids=pid)['query']['pages'][str(pid)]
        body=p.get('extract','').strip(); url=p.get('fullurl',f'https://ru.wikipedia.org/?curid={pid}')
        if len(body)<1000: continue
        text=f"{p['title']}\nИсточник: {url}\nЛицензия: CC BY-SA 4.0, авторы и история на странице источника.\n\n{body}"
        tmp=target.with_suffix('.tmp'); tmp.write_text(text,encoding='utf-8'); tmp.replace(target); store.add(url,text); count+=1
        if count>=2: break
    return count

def attach_scheduler(app,menu):
    import tkinter as tk
    from tkinter import messagebox,ttk
    from .gui import APP_HOME,DATA_DIR,CONFIG_PATH,BG,TEXT,PANEL
    path=APP_HOME/'autonomous.json'; cfg=DEFAULT.copy()
    try: cfg.update(json.loads(path.read_text(encoding='utf-8')))
    except (OSError,ValueError): pass
    enabled=tk.BooleanVar(value=cfg['enabled']); app.auto_enabled=enabled
    def persist_enabled(*args):
        cfg['enabled']=enabled.get()
        path.write_text(json.dumps(cfg,ensure_ascii=False,indent=2),encoding='utf-8')
    enabled.trace_add('write',persist_enabled)
    page=app.pages['Самообучение']; canvas=tk.Canvas(page,bg=BG,highlightthickness=0); canvas.pack(side='left',fill='both',expand=True)
    bar=ttk.Scrollbar(page,command=canvas.yview); bar.pack(side='right',fill='y'); canvas.configure(yscrollcommand=bar.set)
    f=tk.Frame(canvas,bg=BG); win=canvas.create_window(0,0,anchor='nw',window=f); f.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all'))); canvas.bind('<Configure>',lambda e:canvas.itemconfigure(win,width=e.width))
    app.label(f,'Приоритетные направления (через запятую)',12,bold=True).pack(anchor='w'); topics=tk.Text(f,height=3,wrap='word',bg=PANEL,fg=TEXT); topics.pack(fill='x'); topics.insert('1.0',cfg['topics'])
    vs={}
    for key,label in [('parallel','Собирать знания во время обучения'),('web','Сбор открытых знаний из Википедии'),('learn','Автоматическое обучение весов'),('gaps','Приоритет тем с меньшим числом собранных материалов'),('quality','Контроль validation loss'),('backup','Резервная копия весов'),('corrections','Включать исправленные диалоги'),('night','Разрешить обучение ночью (23:00–07:00)'),('startup','Запуск программы вместе с Windows')]:
        v=tk.BooleanVar(value=cfg[key]); vs[key]=v; tk.Checkbutton(f,text=label,variable=v,bg=BG,fg=TEXT,selectcolor=PANEL,activebackground=BG,activeforeground=TEXT).pack(anchor='w')
    for key,label in [('minutes','Интервал, минут'),('cpu','Доля потоков CPU, %'),('gpu','Лимит памяти CUDA, %'),('ram','Мягкий лимит ОЗУ, ГБ')]:
        r=tk.Frame(f,bg=BG); r.pack(fill='x'); app.label(r,label).pack(side='left'); v=tk.StringVar(value=str(cfg[key])); vs[key]=v; ttk.Entry(r,textvariable=v,width=10).pack(side='right')
    status=tk.StringVar(value='Ожидание'); tk.Label(f,textvariable=status,bg=BG,fg=TEXT,wraplength=650).pack(anchor='w',pady=8)
    log=tk.Text(f,height=8,bg=PANEL,fg=TEXT,wrap='word'); log.pack(fill='x'); log.configure(state='disabled')
    def report(s):
        status.set(s); log.configure(state='normal'); log.insert('end',datetime.datetime.now().strftime('%H:%M:%S ')+s+'\n'); log.see('end'); log.configure(state='disabled'); app.log_line(s)
    def save():
        try:
            new={k:v.get() for k,v in vs.items()}; new.update(topics=topics.get('1.0','end').strip(),enabled=enabled.get())
            for k in ('minutes','cpu','gpu','ram'): new[k]=int(new[k])
            if not any(t.strip() for t in new['topics'].split(',')) or not 1<=new['minutes']<=1440 or not 1<=new['cpu']<=100 or not 1<=new['gpu']<=100 or not 1<=new['ram']<=256: raise ValueError('Проверьте параметры')
            if os.name=='nt' and getattr(sys,'frozen',False):
                import winreg,subprocess
                with winreg.CreateKey(winreg.HKEY_CURRENT_USER,r'Software\Microsoft\Windows\CurrentVersion\Run') as k:
                    if new['startup']: winreg.SetValueEx(k,'JARVIS AI Studio',0,winreg.REG_SZ,subprocess.list2cmdline([sys.executable]))
                    else:
                        try: winreg.DeleteValue(k,'JARVIS AI Studio')
                        except FileNotFoundError: pass
            cfg.update(new); path.write_text(json.dumps(cfg,ensure_ascii=False,indent=2),encoding='utf-8'); return True
        except Exception as e: messagebox.showerror('Настройки',str(e)); return False
    def start():
        enabled.set(True)
        if not save(): enabled.set(False)
        else: report('Автономное обучение включено')
    def stop():
        enabled.set(False)
        cfg['enabled']=False
        path.write_text(json.dumps(cfg,ensure_ascii=False,indent=2),encoding='utf-8')
        if app.training and getattr(app,'auto_running',False): app.stop_event.set()
        report('Остановлено')
    row=tk.Frame(f,bg=BG); row.pack(fill='x'); app.button(row,'Сохранить',save).pack(side='left'); app.button(row,'Запустить',start,True).pack(side='left'); app.button(row,'Пауза / стоп',stop).pack(side='left')
    next_run=0; busy=False; index=0; counts={}; results=__import__('queue').Queue()
    def tick():
        nonlocal next_run,busy,index
        try:
            allowed=cfg['night'] or 7<=datetime.datetime.now().hour<23
            if not allowed and app.training and getattr(app,'auto_running',False): app.stop_event.set()
            if busy:
                try: topic,n,error=results.get_nowait()
                except __import__('queue').Empty: return
                busy=False; app.collecting=False; counts[topic]=counts.get(topic,0)+n; report(f'{topic}: новых источников {n}'+(f'; {error}' if error else '')); app.refresh_files()
                if enabled.get() and allowed and cfg['learn'] and not app.training and not app.chat_busy and not app.voice_busy and not error: train()
            elif enabled.get() and allowed and time.monotonic()>=next_run and not (app.chat_busy or app.voice_busy) and (not app.training or (cfg['parallel'] and cfg['web'])):
                next_run=time.monotonic()+cfg['minutes']*60
                ts=[x.strip() for x in cfg['topics'].split(',') if x.strip()]; topic=min(ts,key=lambda t:(counts.get(t,0), (ts.index(t)-index)%len(ts))) if cfg['gaps'] else ts[index%len(ts)]; index+=1
                if cfg['web']:
                    import psutil
                    if psutil.virtual_memory().percent>85: return
                    busy=True; app.collecting=True; report('Изучаю: '+topic)
                    def worker():
                        try: results.put((topic,collect(topic,DATA_DIR,app.store),''))
                        except Exception as e: results.put((topic,0,str(e)))
                    threading.Thread(target=worker,daemon=True).start()
                elif cfg['learn']: train()
        except Exception as e: enabled.set(False); report(str(e))
        finally: app.root.after(2000,tick)
    def train():
        import psutil
        c=json.loads(CONFIG_PATH.read_text(encoding='utf-8')); c.update(cpu_threads=max(1,(os.cpu_count() or 1)*cfg['cpu']//100),gpu_memory_percent=cfg['gpu'],ram_limit_gb=min(cfg['ram'],psutil.virtual_memory().total/2**30)); CONFIG_PATH.write_text(json.dumps(c,indent=2),encoding='utf-8')
        app.autonomous_cfg=cfg.copy(); app.start_training(automatic=True)
    menu.add_command(label='Настроить интервал и расписание',command=lambda:app.show_page('Самообучение')); menu.add_command(label='Автообучение включено',command=start); menu.add_command(label='Только в ночном окне',command=lambda:app.show_page('Самообучение'))
    app.root.after(2000,tick)
