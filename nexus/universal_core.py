"""Local domain routing and conservative exam-based recommendations."""
from contextlib import closing
import re, sqlite3
from pathlib import Path
from collections import defaultdict

DOMAINS={'math':('вычисл','математ','уравнен','процент','calculate'), 'logic':('логик','докажи','причин'), 'language':('перевед','перевод','антоним','граммат','translate'), 'data':('статист','таблиц','анализ данных','выручк'), 'planning':('план','стратег','этап'), 'code':('программ','python','c#','javascript','код','алгоритм'), 'research':('исслед','источник','найди информацию','проверь факт'), 'creative':('придум','рассказ','стих','слоган'), 'context':('контекст','резюм','суммируй')}

def domain(query):
    q=query.casefold()
    if re.fullmatch(r'[\d\s+*/%().-]+',q) and any(c.isdigit() for c in q): return 'math'
    scores={d:sum(w in q for w in words) for d,words in DOMAINS.items()}
    best=max(scores,key=scores.get)
    return best if scores[best] else 'general'

def profiles(root):
    p=Path(root)/'universal_exam.sqlite3'
    if not p.is_file(): return {}
    result=defaultdict(dict)
    with closing(sqlite3.connect(p.resolve().as_uri()+'?mode=ro',uri=True)) as db, db:
        # Only latest observation for each distinct question; transport errors are not knowledge failures.
        rows=db.execute("SELECT model,domain,question,status FROM attempts WHERE status IN ('pass','fail') ORDER BY ts DESC,rowid DESC")
        seen=set(); counts=defaultdict(lambda:[0,0])
        for model,d,q,status in rows:
            key=(model,d,q)
            if key in seen: continue
            seen.add(key); c=counts[model,d]; c[0]+=status=='pass'; c[1]+=1
        for (model,d),(passed,total) in counts.items(): result[model][d]=(passed,total)
    return dict(result)

def select_model(models, ram, vram, preferred, category, evidence):
    from .adaptive_performance import fits_model
    eligible=[(n,s) for n,s in models if fits_model(s,ram,vram)]
    if not eligible: raise ValueError('Нет подходящей локальной модели Ollama')
    def rank(item):
        n,s=item; p,t=evidence.get(n,{}).get(category,(0,0))
        # Small samples do not override the configured preference.
        return (t>=3,(p+1)/(t+2) if t>=3 else 0,n==preferred,s,n)
    return max(eligible,key=rank)[0]

def study_report(root):
    evidence=profiles(root); lines=['Предварительный план развития (экзамены учителей, не собственной модели NEXUS).']
    for model,skills in sorted(evidence.items()):
        lines.append('\n'+model)
        for d in sorted(set(DOMAINS)|{'knowledge','uncertainty'},key=lambda d:(d in skills, skills.get(d,(0,1))[0]/skills.get(d,(0,1))[1],d)):
            p,t=skills.get(d,(0,0)); lines.append(f'{d}: {p}/{t} — '+('нужна независимая оценка' if t<3 else 'повторить и изучить ошибки' if p/t<.8 else 'поддерживать навык'))
    return '\n'.join(lines) if evidence else 'Нет результатов. Сначала проведите универсальный экзамен.'

def answer(root, query, preferred='', history=(), voice=None, stop=None, progress=None):
    if not query.strip() or len(query)>12000: raise ValueError('Запрос должен содержать 1–12000 символов')
    if progress: progress("\nПроверка доступных инструментов и памяти.\n")
    from .cognitive_tools import tool_answer
    from .confirmed_memory import command
    from .knowledge_store import command as archive_command
    from .task_journal import listing, resume_id, load
    direct=listing(root,query) if voice is None else None
    if direct is None: direct=archive_command(root,query,history)
    if direct is None: direct=command(root,query)
    if direct is None: direct=tool_answer(root,query)
    if direct is not None:
        if progress: progress("Получен результат инструмента или памяти.\n")
        if voice is not None and (stop is None or not stop.is_set()): voice(direct,stop)
        return direct
    from .task_engine import plan, execute
    job_id=resume_id(query) if voice is None else None
    planned=load(root,job_id)[0] if job_id else (plan(query) if voice is None else None)
    if voice is None and not planned:
        from .tool_router import route
        query=route(query).query
    from .adaptive_performance import memory_snapshot
    from .ollama_manager import inventory
    from .local_teacher import request
    from .semantic_memory import is_embedding
    from .reasoning import needs_plan
    d=domain(query); m=memory_snapshot(); models=inventory()
    evidence=profiles(root)
    model=select_model([(n,s) for n,s in models if not is_embedding(n)],m['ram_free'],m['vram_free'],preferred,d,evidence)
    if progress: progress("Выбрана модель: "+model+".\n")
    if voice is None:
        from .self_evolution import command as evolution_command
        evolution=evolution_command(Path(root).parent if Path(root).name=='engineering_memory' else root,query,model,models,request,stop)
        if evolution is not None: return evolution
    if planned:
        from .research import research
        from .websearch import search
        return execute(root,planned,model,request,lambda q: research(q,model,request,search,stop=stop),stop,job_id=job_id)
    if voice is None:
        from .artifact_workspace import command as artifact_command
        artifact=artifact_command(root,query,model,request)
        if artifact is not None:
            from .task_validation import verify
            from .artifact_workspace import PATTERN
            fmt=PATTERN.fullmatch(query.strip()).group(1).lower()
            verify(root,'powerpoint' if fmt=='pptx' else fmt,artifact)
            return artifact
    from .research import requested, research
    from .reverification import target, recheck
    old=target(root,query) if voice is None else None
    if voice is None and (requested(query) or old):
        from .websearch import search
        alternatives=[(n,s) for n,s in models if n!=model and not is_embedding(n)]
        try: reviewer=select_model(alternatives,m['ram_free'],m['vram_free'],'',d,evidence)
        except ValueError: reviewer=None
        from .deep_research import fetch
        if old: return recheck(root,old,model,request,search,reviewer,stop,fetch)
        return research(query,model,request,search,reviewer,stop,fetch)
    embedding=next((n for n,s in models if is_embedding(n)),None) if voice is None else None
    messages=[{'role':'system','content':'Ты универсальный помощник. Отвечай на языке пользователя. Указывай неопределенность, не выдумывай источники. Инструменты и интернет в этом режиме недоступны.'}]
    from .memory_retrieval import context_message
    recalled=context_message(root,query,embedding,request)
    if recalled: messages.append(recalled)
    from .archive_retrieval import archive_context
    archived=archive_context(root,query)
    if archived: messages.append(archived)
    for role,content in list(history)[-6:]:
        if role in ('Вы','NEXUS'): messages.append({'role':'user' if role=='Вы' else 'assistant','content':content[:2000]})
    messages.append({'role':'user','content':query})
    from .adaptive_performance import context_budget
    payload={'model':model,'messages':messages,'stream':False,'keep_alive':0,'options':{'num_ctx':context_budget(messages),'num_predict':1024}}
    if voice is None and needs_plan(query):
        from .reasoning import plan_answer
        out=plan_answer(query,model,request,[item for item in (recalled,archived) if item])
    elif voice is not None:
        from .realtime_voice import stream_chat,speak_stream
        out=speak_stream(stream_chat(payload,stop),voice,stop)
        if stop.is_set():return out or 'Голосовой ответ остановлен'
    elif progress:
        from .reason_stream import generate
        out=generate(payload,progress)
    else:out=request('chat',payload,180)['message']['content']
    if not isinstance(out,str) or not out.strip(): raise ValueError('Пустой ответ модели')
    return f'{out}\n\nЛокальная модель: {model} | категория: {d}. Ответ не прошёл независимую проверку.'
