"""Bounded teacher collection; all responses require review before SFT."""
import json,time,os
from pathlib import Path
from .cancellation import check

def cycle(root,topics,permitted,stop=None,fetch=None,now=None,report=None):
    if not permitted: raise ValueError('Нет разрешения на автоматические запросы')
    check(stop)
    root=Path(root); topics=[t.strip() for t in topics if t.strip()]
    if not topics:return 'Алиса: нет тем'
    pending=root/'alice_pending'
    if pending.exists() and sum(1 for _ in pending.glob('*.json'))>=10:return 'Алиса: очередь проверки заполнена (10 файлов)'
    path=root/'alice_schedule.json'; now=time.time() if now is None else now
    try: state=json.loads(path.read_text(encoding='utf-8'))
    except (OSError,ValueError):state={}
    if now<float(state.get('next',0)):return 'Алиса: ожидание следующего запроса'
    index=int(state.get('index',0)); topic=topics[index%len(topics)]
    root.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix('.tmp'); tmp.write_text(json.dumps({'index':index+1,'next':now+180}),encoding='utf-8'); os.replace(tmp,path)
    if fetch is None:
        from .alice_browser import collect
        fetch=lambda *args:collect(*args,report=report)
    result=fetch(root,topic,10,True,stop)
    check(stop)
    return f'Алиса: {topic}; ответ ожидает проверки: {result}'
