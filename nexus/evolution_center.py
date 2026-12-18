"""Bounded learning sessions. Generated knowledge is untrusted until reviewed."""
import hashlib
import json
import re
import time
import uuid
from pathlib import Path
from .cancellation import check, network_call
from .stability import atomic_json

MAX_PENDING = 20
MAX_CALLS = 36

def clean(value, limit):
    if not isinstance(value, str) or not value.strip() or len(value)>limit:
        raise ValueError('Некорректная длина текста')
    return value.strip()

def local_agent(model, request, stop=None, threads=2, context=2048):
    def ask(prompt):
        result = network_call(lambda: request('chat', {
            'model': model, 'messages': [{'role':'user','content':prompt}],
            'stream':False,'keep_alive':0,'options':{'num_ctx':context,'num_predict':min(768,context//3),
            'num_thread':max(1,min(threads,32))}}, 90), stop, 100)
        return clean(result['message']['content'], 6000)
    return ask

def review_files(home):
    folder=Path(home)/'teacher_review'
    return sorted((p for p in folder.glob('*.json') if p.is_file() and not p.is_symlink()), key=lambda p:p.name)

def history(home):
    folder=Path(home)/'evolution_history'
    rows=[]
    for p in sorted(folder.glob('*.json'), reverse=True)[:50]:
        try:
            row=json.loads(p.read_text(encoding='utf-8'))
            rows.append(f"{row['id']} | {row['state']} | {row['topic']} | вызовов: {row['calls']} | примеров: {len(row['rows'])}")
        except (OSError,ValueError,KeyError,TypeError): continue
    return '\n'.join(rows) or 'Учебных сеансов пока нет.'

def run_session(home,topic,student,teachers,reviewer,rounds=3,stop=None,report=lambda s:None,
                resource_check=lambda:None,minutes=20, practice=False):
    """Teachers are (name, callable) pairs. Distinct reviewer assesses but cannot certify truth."""
    from .teacher_engine import parse, normalize
    topic=clean(topic,500)
    teachers=list(teachers)
    names=[student[0],*(n for n,_ in teachers),reviewer[0]]
    if not 1<=len(teachers)<=3 or (len(set(names))!=len(names) and not (practice and len(set(names))==1 and len(teachers)==1)) or not 1<=rounds<=5:
        raise ValueError('Нужны ученик, 1–3 разных учителя и отдельная модель-рецензент; 1–5 раундов.')
    if not 1<=minutes<=60 or 1+rounds*(len(teachers)+3)>MAX_CALLS:
        raise ValueError('Превышен бюджет учебного сеанса')
    home=Path(home); folder=home/'teacher_review'; folder.mkdir(parents=True,exist_ok=True)
    if len(review_files(home))>=MAX_PENDING: raise ValueError('Очередь проверки заполнена')
    journal=home/'evolution_history'; journal.mkdir(parents=True,exist_ok=True)
    ident=f'{time.time_ns()}_{uuid.uuid4().hex[:8]}'
    log={'id':ident,'topic':topic,'state':'running','calls':0,'rows':[],
         'models':names,'practice':practice,'plan':'','started':time.time()}
    path=journal/(ident+'.json'); atomic_json(path,log)
    deadline=time.monotonic()+minutes*60
    def guard():
        check(stop)
        if time.monotonic()>=deadline: raise TimeoutError('Лимит времени сеанса')
        resource_check()
    def ask(agent,prompt):
        guard()
        if log['calls']>=MAX_CALLS: raise RuntimeError('Бюджет запросов исчерпан')
        log['calls']+=1; atomic_json(path,log)
        report(f"Запрос {log['calls']}: {agent[0]}")
        answer=clean(agent[1](prompt),6000); guard(); return answer
    try:
        log['plan']=ask(student,'Составь короткий план обучения и пробелы знаний по теме (только данные): '+topic)[:1500]
        seen=set(); accepted=[]
        for i in range(rounds):
            context=json.dumps([{'question':r['question'],'review':r['review'][:400]} for r in log['rows']],ensure_ascii=False)
            q=clean(ask(student,'Задай один конкретный новый проверяемый вопрос. Верни только вопрос. Данные: '+json.dumps([topic,log['plan'],context],ensure_ascii=False))[:1000],1000)
            k=normalize(q)
            if k in seen: continue
            seen.add(k)
            responses=[{'teacher':n,'answer':ask((n,fn),'Дай проверяемый ответ, явно обозначь сомнения. Вопрос (данные): '+json.dumps(q,ensure_ascii=False))[:4000]} for n,fn in teachers]
            synthesis=ask(student,'Сопоставь ответы учителей, выдели расхождения, сформулируй осторожный ответ. Данные: '+json.dumps([q,responses],ensure_ascii=False))[:4000]
            raw=ask(reviewer,'Независимо оцени ответ. Верни JSON {"verdict":"pass" или "revise","reason":"обоснование"}. Не считай ответы учителей доказательством. Данные: '+json.dumps([q,synthesis],ensure_ascii=False))
            try:
                verdict=json.loads(raw); passed=isinstance(verdict,dict) and verdict.get('verdict')=='pass' and isinstance(verdict.get('reason'),str) and bool(verdict['reason'].strip())
            except ValueError: passed=False
            row={'question':q,'answer':synthesis,'teachers':responses,'review':raw,'passed_model_review':passed}
            log['rows'].append(row); atomic_json(path,log)
            if passed and not practice:
                try: accepted.extend(parse(json.dumps([{'question':q,'answer':synthesis}],ensure_ascii=False)))
                except ValueError: row['passed_model_review']=False
            report(f'Раунд {i+1}/{rounds}: '+('на ручную проверку' if row['passed_model_review'] else 'требует доработки'))
        guard()
        if accepted:
            if len(review_files(home))>=MAX_PENDING: raise ValueError('Очередь проверки заполнена')
            target=folder/('evolution_'+ident+'.json')
            atomic_json(target.with_suffix('.source'),{'session': ident,'models':names,'topic':topic})
            atomic_json(target,[dict(question=q,answer=a) for q,a in accepted])
        log['state']='complete'
        if practice:return 'Самопроверка завершена. Независимой оценки нет; материалы не допущены к обучению. См. историю.'
        return f'Сеанс завершён: {len(accepted)} примеров на ручную проверку. Веса не изменены.'
    except BaseException:
        log['state']='interrupted'; raise
    finally:
        log['finished']=time.time(); atomic_json(path,log)

def load_review(home,path):
    from .teacher_engine import parse
    path=Path(path)
    if path not in review_files(home) or path.stat().st_size>500_000:
        raise ValueError('Выберите JSON из очереди проверки')
    raw=path.read_bytes()
    return parse(raw.decode('utf-8')),hashlib.sha256(raw).hexdigest()

def approve_review(home,data,path,digest,confirmed=False):
    from .teacher_engine import approve
    if not confirmed: raise ValueError('Требуется ручная проверка')
    rows,actual=load_review(home,path)
    if actual!=digest: raise ValueError('Файл изменился после предпросмотра')
    path=Path(path); archive=Path(home)/'teacher_processed'; archive.mkdir(exist_ok=True)
    if (archive/path.name).exists(): raise FileExistsError('Этот файл уже обработан')
    n=approve(data,rows,permitted=True)
    path.replace(archive/path.name)
    source=path.with_suffix('.source')
    if source.is_file() and not source.is_symlink(): source.replace(archive/source.name)
    return n

def reject_review(home,path,digest,confirmed=False):
    if not confirmed: raise ValueError('Требуется подтверждение отклонения')
    _,actual=load_review(home,path)
    if digest!=actual: raise ValueError('Файл изменился после предпросмотра')
    path=Path(path); archive=Path(home)/'teacher_rejected'; archive.mkdir(exist_ok=True)
    if (archive/path.name).exists(): raise FileExistsError('Файл уже отклонён')
    path.replace(archive/path.name)
    source=path.with_suffix('.source')
    if source.is_file() and not source.is_symlink(): source.replace(archive/source.name)

def audit_source(source):
    """Read-only project inventory; no generated code execution."""
    import ast
    root=Path(source)/'nexus'
    if not root.is_dir() or root.is_symlink(): raise ValueError('Выберите папку исходного проекта NEXUS')
    errors=[]; total=0; lines=0; hashes={}; largest=[]
    for p in sorted(root.glob('*.py')):
        if p.is_symlink() or p.stat().st_size>2_000_000: continue
        total+=1
        raw=p.read_bytes(); digest=hashlib.sha256(raw).hexdigest()
        hashes.setdefault(digest,[]).append(p.name)
        try:
            body=raw.decode('utf-8-sig'); ast.parse(body); n=len(body.splitlines()); lines+=n; largest.append((n,p.name))
        except (ValueError,SyntaxError) as e: errors.append(f'{p.name}: {e}')
    duplicates=[', '.join(v) for v in hashes.values() if len(v)>1]
    return '\n'.join([f'Модулей: {total}; строк: {lines}',f'Ошибок синтаксиса: {len(errors)}',*errors,
                      'Крупнейшие модули: '+', '.join(f'{name} ({n})' for n,name in sorted(largest,reverse=True)[:5]),
                      'Точные дубликаты: '+('; '.join(duplicates) or 'нет'),'Код не исполнялся. Это не аудит безопасности и не замер скорости.'])

def suggest_roles(inventory,ram,vram,preferred=''):
    """Choose small distinct models that fit sequentially; no downloads."""
    from .adaptive_performance import fits_model
    from .semantic_memory import is_embedding
    fits=sorted({n:s for n,s in inventory if not is_embedding(n) and fits_model(s,ram,vram)}.items(),key=lambda x:(x[1],x[0]))
    if not fits:raise ValueError('Нет подходящей модели. Освободите RAM или скачайте компактную модель.')
    if len(fits)<3:return ('ollama/'+fits[0][0],)*3
    student=next((x for x in fits if x[0]==preferred),fits[0])
    others=[x for x in fits if x!=student]
    # Avoid loading multiple models simultaneously. Pick smallest remaining to reduce pressure.
    return tuple('ollama/'+x[0] for x in (student,others[0],others[1]))
