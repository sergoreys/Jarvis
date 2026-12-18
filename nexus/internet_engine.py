"""Persistent per-topic query rotation and bounded search history."""
import json, hashlib, datetime
from pathlib import Path

SUFFIXES=('', 'основные понятия и определения', 'правила и теория', 'учебные примеры и объяснения', 'практические задачи и решения', 'частые ошибки и их исправление')

def next_query(root, topic):
    root=Path(root); root.mkdir(parents=True,exist_ok=True)
    path=root/'internet_queue.json'
    try:
        state=json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(state,dict): state={}
    except (OSError,ValueError): state={}
    topic=' '.join(topic.split())[:300]
    key=hashlib.sha256(topic.casefold().encode()).hexdigest()
    try: index=max(0,int(state.get(key,0)))%len(SUFFIXES)
    except (TypeError,ValueError): index=0
    state[key]=(index+1)%len(SUFFIXES)
    tmp=path.with_suffix('.tmp'); tmp.write_text(json.dumps(state,ensure_ascii=False),encoding='utf-8'); tmp.replace(path)
    return ' '.join(filter(None,(topic,SUFFIXES[index])))

def record(root,topic,query,provider,status,count=0):
    path=Path(root)/'internet_history.jsonl'
    row=dict(time=datetime.datetime.now().astimezone().isoformat(timespec='seconds'),topic=topic,query=query,provider=provider,status=status,count=count)
    try:
        if path.exists() and path.stat().st_size>1_000_000:
            path.replace(path.with_suffix('.previous.jsonl'))
        with path.open('a',encoding='utf-8') as f: f.write(json.dumps(row,ensure_ascii=False)+'\n')
    except OSError: pass

def history(root,limit=100):
    path=Path(root)/'internet_history.jsonl'; rows=[]
    try:
        for line in path.read_text(encoding='utf-8').splitlines()[-limit:]:
            try:
                r=json.loads(line); rows.append(f"{r['time']} | {r['provider']} | {r['query']} | {r['status']} | {r['count']}")
            except (ValueError,KeyError,TypeError): continue
    except OSError: pass
    return '\n'.join(rows) or 'История пока пуста.'
