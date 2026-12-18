"""Teacher prompt and reviewed dialogue import; no automated Alice access."""
import hashlib
import json
from pathlib import Path
from .sft import pairs


def prompt(topic, count=10):
    topic = topic.strip()
    if not topic or len(topic)>500 or not 1<=count<=50:
        raise ValueError('Укажите тему и количество от 1 до 50.')
    return (f'Подготовь {count} разных учебных вопросов и точных ответов на русском языке по теме: {topic}. '
            'Ответы должны быть самостоятельными, краткими, проверяемыми. Не выдумывай факты. '
            'Верни только JSON-массив объектов с полями question и answer, без пояснений. '
            'Не используй персональные данные и длинные цитаты.')


def parse(raw):
    from .json_import import repair
    raw=raw.strip()
    if raw.startswith('```') and raw.endswith('```'):
        raw=raw.split('\n',1)[1].rsplit('```',1)[0].strip()
    rows=json.loads(repair(raw))
    if not isinstance(rows,list) or not rows: raise ValueError('Ожидается непустой массив примеров.')
    result=[]; seen=set()
    for row in rows:
        if not isinstance(row,dict) or not all(isinstance(row.get(k),str) for k in ('question','answer')):
            raise ValueError('Каждый пример должен содержать question и answer.')
        q,a=(' '.join(row[k].split()) for k in ('question','answer'))
        if not q or not a or len(q)>1000 or len(a)>4000 or any(s in q or s in a for s in ('Пользователь:','Ассистент:','\ufffd')):
            raise ValueError('Пустой, слишком длинный или повреждённый пример.')
        key=normalize(q)
        if key in seen: continue
        seen.add(key); result.append((q,a))
    return result


def normalize(q): return ' '.join(q.casefold().split())


def approve(root, rows, permitted=False, manual=False):
    if not permitted: raise ValueError('Необходимо подтвердить право использования и проверку ответов.')
    # Validate again even when invoked outside the GUI.
    rows=parse(json.dumps([dict(question=q,answer=a) for q,a in rows],ensure_ascii=False))
    root=Path(root); existing={normalize(q) for q,a in pairs(root)}
    fresh=[(q,a) for q,a in rows if normalize(q) not in existing]
    if not fresh:return 0
    body='\n\n'.join(f'Пользователь: {q}\nАссистент: {a}' for q,a in fresh)+'\n'
    folder=root/('manual_examples' if manual else 'teacher_approved'); folder.mkdir(parents=True,exist_ok=True)
    target=folder/(('dialogues_' if manual else 'alice_')+hashlib.sha256(body.encode()).hexdigest()[:20]+'.txt')
    try:
        with target.open('x',encoding='utf-8') as f:f.write(body)
    except FileExistsError:return 0
    return len(fresh)
