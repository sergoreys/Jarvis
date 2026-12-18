"""Local Ollama teacher. Generated examples remain outside the training corpus."""
import json, os, time, re
from pathlib import Path
from urllib.request import Request, build_opener, ProxyHandler
from .cancellation import check
from .teacher_engine import prompt, parse

MODELS=('qwen2.5:0.5b','qwen2.5:1.5b','qwen2.5:3b','qwen2.5:7b','qwen2.5-coder:1.5b','qwen2.5-coder:3b','qwen2.5-coder:7b','deepseek-coder:6.7b','llama3.2:3b')
def recommend(ram):
    return MODELS[0] if ram<6 else MODELS[1] if ram<12 else MODELS[2] if ram<24 else MODELS[3]

def request(endpoint, payload=None, timeout=30):
    req=Request('http://127.0.0.1:11434/api/'+endpoint, data=None if payload is None else json.dumps(payload).encode(),headers={'Content-Type':'application/json'})
    with build_opener(ProxyHandler({})).open(req,timeout=timeout) as response:
        raw=response.read(4_000_001)
    if len(raw)>4_000_000: raise ValueError('Ответ Ollama слишком большой')
    result=json.loads(raw)
    if result.get('error'): raise RuntimeError(result['error'])
    return result

def installed():
    return [x['name'] for x in request('tags').get('models',[]) if isinstance(x.get('name'),str)]

def normalize_model(model):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._/-]*(?::[A-Za-z0-9._-]+)?',model) or len(model)>200 or '..' in model: raise ValueError('Некорректное имя модели Ollama')
    return model if ':' in model else model+':latest'

# Approximate sizes for default tags, not registry metadata.
SIZES=dict(zip(MODELS,(.5,1.0,2.0,4.7,1.0,2.0,4.7,3.8,2.0)))
def disk_preflight(model):
    import shutil
    from .system_health import model_directory
    folder=model_directory()
    while not folder.exists() and folder.parent!=folder: folder=folder.parent
    free=shutil.disk_usage(folder).free
    estimate=SIZES.get(model)
    if free < 256*2**20: raise OSError('Недостаточно свободного места для загрузки Ollama')
    # Existing shared model layers may reduce the actual required space.
    if estimate and free < estimate*1e9: return f'ВНИМАНИЕ: свободно {free/1e9:.2f} ГБ при ориентире {estimate} ГБ. Ollama может использовать общие слои.'
    return f'Свободно на предполагаемом диске Ollama: {free/1e9:.1f} ГБ'+(f'; размер модели около {estimate} ГБ (проверьте место)' if estimate else '; размер модели неизвестен')

class PullProgress:
    def __init__(self):
        self.layers={}; self.started=time.monotonic(); self.last=0; self.initial=0
    def update(self,row):
        total=row.get('total',0); done=row.get('completed',0); digest=row.get('digest')
        if not digest or not isinstance(total,int) or not isinstance(done,int) or total<=0:return None
        done=max(0,min(total,done)); old=self.layers.get(digest)
        if old is None:self.initial+=done
        self.layers[digest]=(total,done)
        now=time.monotonic()
        if now-self.last<.5 and done<total:return None
        self.last=now; size=sum(x[0] for x in self.layers.values()); completed=sum(x[1] for x in self.layers.values()); speed=max(0,completed-self.initial)/max(.1,now-self.started)
        eta=f' • ~{(size-completed)/speed:.0f} с' if speed>0 else ''
        return f'Известные слои: {completed/1e9:.2f}/{size/1e9:.2f} ГБ • {speed/1e6:.1f} МБ/с{eta} • {min(99,100*completed/size):.1f}%'

def error_detail(exc):
    """Keep the original Ollama/network error visible, without dumping a response."""
    from urllib.error import URLError, HTTPError
    if isinstance(exc,HTTPError):
        detail=''
        try:
            raw=exc.read(4096).decode('utf-8',errors='replace')
            try:detail=str(json.loads(raw).get('error',''))
            except (ValueError,AttributeError):detail=raw
        except OSError:pass
        return f'HTTP {exc.code}: '+(' '.join(detail.split())[:600] or str(exc.reason))
    reason=exc.reason if isinstance(exc,URLError) else exc
    detail=' '.join(str(reason).split())[:600] or type(reason).__name__
    if isinstance(reason,ConnectionRefusedError) or getattr(reason,'winerror',None)==10061:
        detail+=' • локальный Ollama не отвечает на 127.0.0.1:11434; запустите приложение Ollama и откройте «Диагностика Ollama»'
    elif isinstance(reason,TimeoutError):detail+=' • превышено время ожидания ответа'
    return detail

def require_installed(model):
    model=normalize_model(model)
    try: names=installed()
    except Exception as exc:raise RuntimeError('Не удалось проверить Ollama: '+error_detail(exc)) from exc
    if model not in names:raise RuntimeError('Учитель '+model+' не установлен. Скачайте его или выберите установленную модель.')
    return model

def pull(model,stop=None,report=lambda x:None):
    from urllib.error import URLError, HTTPError
    from http.client import HTTPException
    model=normalize_model(model); check(stop); report(disk_preflight(model))
    req=Request('http://127.0.0.1:11434/api/pull',data=json.dumps({'model':model,'stream':True}).encode(),headers={'Content-Type':'application/json'})
    for attempt in range(3):
        check(stop); progress=PullProgress(); last_status=None
        report(f'Загрузка {model}: попытка {attempt+1}/3')
        try:
            with build_opener(ProxyHandler({})).open(req,timeout=120) as response:
                for line in response:
                    check(stop)
                    if len(line)>1_000_000: raise ValueError('Слишком длинная строка прогресса Ollama')
                    if not line.strip():continue
                    try:row=json.loads(line)
                    except (ValueError,UnicodeError) as exc:raise EOFError('Неполная строка ответа Ollama') from exc
                    if not isinstance(row,dict):raise ValueError('Некорректный ответ Ollama')
                    if row.get('error'):
                        detail=str(row['error'])[:600]
                        transient=('timeout','timed out','connection reset','connection refused','unexpected eof','i/o timeout','temporary failure','network is unreachable','tls handshake','connection closed','connection aborted','max retries')
                        if any(x in detail.casefold() for x in transient):raise ConnectionError(detail)
                        raise RuntimeError('Ollama: '+detail)
                    status=row.get('status',''); msg=progress.update(row)
                    if status=='success':
                        check(stop)
                        require_installed(model)
                        check(stop)
                        return 'Модель скачана и подтверждена: '+model
                    if msg:report(msg)
                    elif status and status!=last_status:report(str(status))
                    last_status=status
            raise EOFError('Поток загрузки завершился без подтверждения')
        except (URLError,TimeoutError,ConnectionError,HTTPException,EOFError) as exc:
            detail=error_detail(exc)
            check(stop)
            if isinstance(exc,HTTPError) and exc.code<500 and exc.code not in (408,429):
                raise RuntimeError('Загрузка отклонена: '+detail) from exc
            if attempt==2:raise RuntimeError('Загрузка не подтверждена после трёх попыток: '+detail) from exc
            report(f'Предупреждение: загрузка прервана ({detail}). Повтор {attempt+2}/3; ранее полученные слои могут быть использованы повторно.')
            if stop is not None:stop.wait(2**attempt)
            else:time.sleep(2**attempt)
    raise RuntimeError('Загрузка не подтверждена')

def unload(model):
    request('generate',{'model':model,'keep_alive':0},30)
    if any(x.get('name')==model or x.get('model')==model for x in request('ps').get('models',[])):
        raise RuntimeError('Учитель ещё находится в памяти')

def generate(home,model,topic,count,threads,stop=None):
    import psutil
    check(stop)
    if model not in installed(): raise ValueError('Сначала скачайте модель')
    from .adaptive_performance import fits_model
    size=next((x.get('size',0) for x in request('tags').get('models',[]) if x.get('name')==model),0)
    available=psutil.virtual_memory().available
    if not fits_model(size,available,0): raise MemoryError(f'Недостаточно RAM для {model}: свободно {available/2**30:.2f} ГБ; размер модели {size/2**30:.2f} ГБ. Закройте приложения или выберите меньшую модель.')
    if not 1<=count<=10: raise ValueError('За запрос от 1 до 10 примеров')
    schema={'type':'array','items':{'type':'object','properties':{'question':{'type':'string'},'answer':{'type':'string'}},'required':['question','answer']}}
    try:
        result=request('chat',{'model':model,'messages':[{'role':'user','content':prompt(topic,count)+' Не выдумывай текущее время, адреса или личный опыт.'}],'format':schema,'stream':False,'keep_alive':0,'options':{'num_ctx':2048,'num_predict':1536,'num_thread':max(1,min(threads,os.cpu_count() or 1))}},180)
        check(stop)
        raw=result['message']['content']; rows=parse(raw)
        if len(rows)>count: rows=rows[:count]
        folder=Path(home)/'teacher_review'; folder.mkdir(parents=True,exist_ok=True)
        target=folder/f'ollama_{time.time_ns()}.json'; tmp=target.with_suffix('.tmp')
        tmp.write_text(json.dumps([dict(question=q,answer=a) for q,a in rows],ensure_ascii=False,indent=2),encoding='utf-8'); tmp.replace(target)
        target.with_suffix('.source').write_text(model+'\n'+topic,encoding='utf-8')
    finally:
        unload(model)
    return f'Подготовлено {len(rows)} диалогов для проверки: {target}. Импортируйте JSON после проверки; веса не изменены.'
