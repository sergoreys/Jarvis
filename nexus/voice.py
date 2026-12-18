"""Local voice conversation with adaptive silence detection."""
import json, re, threading, queue, time, math, array

def spoken_text(text):
    return re.sub(r'https?://\S+', '', text).strip()

def speak(text, voice_id=None, stop=None, rate=175):
    import pyttsx3
    if stop is not None and stop.is_set(): return
    engine=pyttsx3.init()
    try:
        engine.setProperty("rate",rate)
        for voice in engine.getProperty('voices'):
            if voice_id:
                if voice.id == voice_id: engine.setProperty('voice',voice.id); break
                continue
            if any(x in (str(voice.id)+' '+str(voice.name)+' '+str(voice.languages)).lower() for x in ('russian','ru-ru','ru_ru','irina','pavel')):
                engine.setProperty('voice',voice.id); break
        engine.say(spoken_text(text))
        if stop is None:
            engine.runAndWait()
        else:
            engine.startLoop(False)
            try:
                while engine.isBusy() and not stop.is_set():
                    engine.iterate(); time.sleep(.02)
                if stop.is_set(): engine.stop()
            finally: engine.endLoop()
    finally: engine.stop()

class Endpoint:
    def __init__(self, silence=2, wait=30, maximum=180):
        self.silence=silence; self.wait=wait; self.maximum=maximum; self.started=None; self.last=None
    def update(self, elapsed, voiced):
        if voiced:
            if self.started is None: self.started=elapsed
            self.last=elapsed
        if self.started is None: return elapsed>=self.wait
        return elapsed-self.last>=self.silence or elapsed-self.started>=self.maximum

_model_lock=threading.Lock()
_cached_model=(None,None)
def recognition_model(folder):
    global _cached_model
    import vosk
    key=str(folder)
    with _model_lock:
        if _cached_model[0]!=key:
            _cached_model=(key,vosk.Model(key))
        return _cached_model[1]

def listen(folder, silence=2, stop=None, status=lambda x:None, threshold=350, device=None, partial=lambda x:None):
    import vosk, sounddevice as sd
    from collections import deque
    model=recognition_model(folder); audio=queue.Queue(maxsize=100)
    rate=int(sd.query_devices(device, 'input')['default_samplerate']); rec=vosk.KaldiRecognizer(model,rate)
    parts=[]; pre=deque(maxlen=5); endpoint=Endpoint(silence); active=False
    def callback(indata, frames, timing, flags):
        try: audio.put_nowait(bytes(indata))
        except queue.Full: pass
    last_partial=''
    def feed(chunk):
        nonlocal last_partial
        if rec.AcceptWaveform(chunk): parts.append(json.loads(rec.Result()).get('text',''))
        else:
            current=' '.join(parts+[json.loads(rec.PartialResult()).get('partial','')]).strip()
            if current and current!=last_partial:
                last_partial=current; partial(current)
    with sd.RawInputStream(device=device,samplerate=rate,blocksize=max(1,rate//10),channels=1,dtype='int16',callback=callback):
        status('Слушаю…'); start=time.monotonic()
        while not (stop and stop.is_set()):
            elapsed=time.monotonic()-start
            try: chunk=audio.get(timeout=.2)
            except queue.Empty:
                if endpoint.update(elapsed,False): break
                continue
            samples=array.array('h',chunk); rms=math.sqrt(sum(x*x for x in samples)/max(1,len(samples)))
            voiced=rms>=threshold
            if not active:
                pre.append(chunk)
                if voiced:
                    active=True; status('Говорите…')
                    for c in pre: feed(c)
                    pre.clear()
            else: feed(chunk)
            if endpoint.update(elapsed,voiced): break
    if stop and stop.is_set(): return ''
    if not active: return ''
    parts.append(json.loads(rec.FinalResult()).get('text',''))
    return ' '.join(p for p in parts if p).strip()

def start(app):
    from .gui import APP_HOME, CONFIG_PATH
    if app.training or app.chat_busy or app.voice_busy:return
    from .voice_models import MODELS, DEFAULT, ready
    cfg=json.loads(CONFIG_PATH.read_text(encoding='utf-8'))
    name=cfg.get('voice_model',DEFAULT)
    folder=APP_HOME/'voice_models'/(name if name in MODELS else DEFAULT)
    if not ready(folder):
        app.log_line('Выберите и скачайте модель в настройках голоса.'); return
    cfg=json.loads(CONFIG_PATH.read_text(encoding='utf-8')); silence=float(cfg.get('voice_silence',2)); threshold=int(cfg.get('voice_threshold',350))
    app.voice_stop=threading.Event(); app.voice_busy=True; app.voice_status.set('Загрузка модели…')
    def work():
        try: app.q.put(('voice_auto',listen(folder,silence,app.voice_stop,lambda s:app.q.put(('voice_status',s)),threshold)))
        except Exception as e: app.q.put(('voice_error',str(e)))
    threading.Thread(target=work,daemon=True).start()

def stop(app):
    app.voice_loop.set(False)
    if hasattr(app,'voice_stop'): app.voice_stop.set()

def reply(app,text):
    from .gui import CONFIG_PATH
    voice_id=json.loads(CONFIG_PATH.read_text(encoding='utf-8')).get('tts_voice')
    app.voice_busy=True; app.voice_status.set('Озвучивание…')
    def work():
        try: speak(text,voice_id); app.q.put(('voice_done',''))
        except Exception as e: app.q.put(('voice_error',str(e)))
    threading.Thread(target=work,daemon=True).start()

def sensitivity(app):
    from tkinter import simpledialog
    from .gui import CONFIG_PATH
    cfg=json.loads(CONFIG_PATH.read_text(encoding='utf-8'))
    v=simpledialog.askfloat('Голос','Пауза окончания речи (секунды)',initialvalue=cfg.get('voice_silence',2),minvalue=.5,maxvalue=10)
    if v is None:return
    t=simpledialog.askinteger('Голос','Порог громкости RMS (меньше = чувствительнее)',initialvalue=cfg.get('voice_threshold',350),minvalue=30,maxvalue=10000)
    if t is None:return
    cfg.update(voice_silence=v,voice_threshold=t); CONFIG_PATH.write_text(json.dumps(cfg,ensure_ascii=False,indent=2),encoding='utf-8')


def settings(app):
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
    from .gui import APP_HOME, CONFIG_PATH
    from .voice_models import MODELS, DEFAULT, ready, install
    if getattr(app,'voice_window',None) and app.voice_window.winfo_exists():
        app.voice_window.lift(); return
    w=tk.Toplevel(app.root); app.voice_window=w; w.title('Голосовые модели'); w.geometry('680x350')
    cfg=json.loads(CONFIG_PATH.read_text(encoding='utf-8')); root=APP_HOME/'voice_models'
    names=list(MODELS); labels=[f'{MODELS[n]} | {n}' for n in names]
    selected=tk.StringVar(value=labels[names.index(cfg.get('voice_model',DEFAULT))] if cfg.get('voice_model',DEFAULT) in names else labels[0])
    status=tk.StringVar(); events=queue.Queue(); busy=False
    def name(): return names[labels.index(selected.get())]
    def refresh(*args): status.set('Установлена' if ready(root/name()) else 'Не установлена')
    ttk.Label(w,text='Модель распознавания речи (офлайн)').pack(pady=8)
    combo=ttk.Combobox(w,textvariable=selected,values=labels,state='readonly',width=85); combo.pack(padx=10); combo.bind('<<ComboboxSelected>>',refresh)
    ttk.Label(w,textvariable=status).pack(pady=8)
    bar=ttk.Frame(w); bar.pack()
    def download(local=False):
        nonlocal busy
        if busy:return
        n=name(); path=filedialog.askopenfilename(parent=w,filetypes=[('ZIP','*.zip')]) if local else None
        if local and not path:return
        busy=True; combo.configure(state='disabled'); status.set('Подготовка…')
        def work():
            try: install(root,n,path,lambda s:events.put(('progress',s))); events.put(('done','Установлена'))
            except Exception as e: events.put(('done','Ошибка: '+str(e)))
        threading.Thread(target=work,daemon=True).start()
    ttk.Button(bar,text='Скачать',command=download).pack(side='left')
    ttk.Button(bar,text='Импорт ZIP',command=lambda:download(True)).pack(side='left')
    def save():
        if busy or app.voice_busy:return
        if not ready(root/name()): messagebox.showwarning('Модель','Сначала установите модель',parent=w); return
        c=json.loads(CONFIG_PATH.read_text(encoding='utf-8')); c.update(voice_model=name(),tts_voice=voices.get(tts.get())); CONFIG_PATH.write_text(json.dumps(c,ensure_ascii=False,indent=2),encoding='utf-8'); status.set('Настройки сохранены')
    ttk.Label(w,text='Голос озвучивания Windows').pack(pady=10)
    voices={'Автоматически':None}
    try:
        import pyttsx3
        e=pyttsx3.init()
        for v in e.getProperty('voices'): voices[f'{v.name} ({v.id})']=v.id
        e.stop()
    except Exception: pass
    tts=tk.StringVar(value=next((k for k,v in voices.items() if v==cfg.get('tts_voice')),'Автоматически'))
    ttk.Combobox(w,textvariable=tts,values=list(voices),state='readonly',width=85).pack(padx=10)
    ttk.Button(w,text='Сохранить выбор',command=save).pack(pady=8)
    ttk.Button(w,text='Пауза и чувствительность',command=lambda:sensitivity(app)).pack()
    def poll():
        nonlocal busy
        while not events.empty():
            kind,msg=events.get(); status.set(msg)
            if kind=='done': busy=False; combo.configure(state='readonly')
        w.after(150,poll)
    def close():
        if busy: messagebox.showinfo('Загрузка','Дождитесь завершения загрузки.',parent=w)
        else: w.destroy()
    w.protocol('WM_DELETE_WINDOW',close); refresh(); poll()


def microphone_test(device=None):
    import sounddevice as sd
    info=sd.query_devices(device,'input'); rate=int(info['default_samplerate'])
    with sd.RawInputStream(device=device,samplerate=rate,channels=1,dtype='int16') as stream:
        data, overflow=stream.read(rate)
    samples=array.array('h',bytes(data)); rms=math.sqrt(sum(x*x for x in samples)/max(1,len(samples)))
    return f"Микрофон: {info['name']}; частота: {rate} Гц; RMS: {rms:.0f}. " + ('Сигнал обнаружен.' if rms>=30 else 'Очень тихий сигнал: проверьте микрофон и разрешения Windows.')
