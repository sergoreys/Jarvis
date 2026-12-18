"""Persistent rotation; exposure is not evidence of mastery."""
import json
from pathlib import Path
STAGES=('основные определения','простые примеры','практические задачи','типичные ошибки','сравнение и объяснение')
def next_topic(root,topics):
    if not topics: raise ValueError('Нет тем')
    p=Path(root)/'curriculum.json'
    try: n=max(0,int(json.loads(p.read_text(encoding='utf-8'))['position']))
    except (OSError,ValueError,KeyError,TypeError): n=0
    topic=topics[n%len(topics)]; stage=STAGES[(n//len(topics))%len(STAGES)]
    tmp=p.with_suffix('.tmp'); tmp.write_text(json.dumps({'position':n+1}),encoding='utf-8'); tmp.replace(p)
    return f'{topic}: {stage}'
