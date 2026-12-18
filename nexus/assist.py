"""Extractive answers and explicitly approved learning examples."""
import re, hashlib
from pathlib import Path

def terms(text):
    return set(re.findall(r'\w{3,}', text.lower())) - {'что','как','это','для','или','the','and','with'}

def summarize(query, hits):
    from .smart_intelligence import distinct_hits, conflict_hints, source_rating
    conflicts=conflict_hints(hits)
    hits=distinct_hits(hits,len(hits)) if hits else []
    words=terms(query); candidates=[]
    for source, body in hits:
        for sentence in re.split(r'(?<=[.!?])\s+|\n+',body):
            sentence=sentence.strip()
            score=len(words & terms(sentence))
            if score and 25<=len(sentence)<=1200: candidates.append((score,source_rating(source),source,sentence))
    seen=set(); result=[]
    for _,_,source,sentence in sorted(candidates,reverse=True):
        if sentence in seen: continue
        seen.add(sentence); result.append(f'{sentence}\nИсточник: {source}')
        if len(result)==5: break
    return ('Возможное противоречие между источниками; требуется проверка.\n\n' if conflicts else '') + 'Подборка релевантных утверждений (не проверка фактов):\n\n'+'\n\n'.join(result) if result else 'Недостаточно релевантных данных для ответа.'

def correction(folder, question, answer):
    if not question.strip() or not answer.strip(): raise ValueError('Пустой пример')
    p=Path(folder)/('correction_'+hashlib.sha256(question.encode()).hexdigest()[:20]+'.txt')
    tmp=p.with_suffix('.tmp'); tmp.write_text(f'Пользователь: {question}\nАссистент: {answer}\n',encoding='utf-8'); tmp.replace(p)
    return p

def research(query):
    from .websearch import search
    from .knowledge import fetch_page
    hits=[]
    for url,title,snippet in search(query,3):
        try: body=fetch_page(url)
        except Exception: body=snippet
        hits.append((url,body))
    return summarize(query,hits)
