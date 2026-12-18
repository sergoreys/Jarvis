"""Evidence-based study scheduling. Exposure never counts as mastery."""
import json, time, math
from pathlib import Path
from collections import defaultdict

STAGES=('основные определения','простые примеры','практические задачи','типичные ошибки','сравнение и объяснение')

def plan(folder, topics=(), now=None):
    now=time.time() if now is None else now
    observations=defaultdict(list)
    try:
        with (Path(folder)/'evaluation.jsonl').open(encoding='utf-8') as f:
            for line in f:
                try:
                    r=json.loads(line); stamp=float(r['timestamp'])
                    if not math.isfinite(stamp) or stamp>now: continue
                    result=r.get('after') if r.get('accepted') is True else r.get('before')
                    groups=defaultdict(dict)
                    for row in (result or {}).get('rows',[]):
                        cat=row.get('category'); q=row.get('question'); passed=row.get('passed')
                        if isinstance(cat,str) and cat and isinstance(q,str) and type(passed) is bool: groups[cat][q]=passed
                    for cat, rows in groups.items(): observations[cat].append((stamp,sum(rows.values())/len(rows),len(rows)))
                except (ValueError,TypeError,KeyError,AttributeError): continue
    except OSError: pass
    result=[]
    for topic in dict.fromkeys([*topics,*observations]):
        if not isinstance(topic,str) or not topic.strip(): continue
        history=sorted(observations[topic]); last,score,n=history[-1] if history else (0,None,0)
        streak=0
        for _,s,count in reversed(history):
            if s<.9 or count<3: break
            streak+=1
        interval=min(30,2**min(streak,5)) if streak else 1
        due=not history or now-last>=interval*86400
        priority=(1-score if score is not None else .4)+(0.5 if due else 0)
        stage=0 if score is None else min(4,int(score*4))
        result.append(dict(topic=topic,score=score,count=n,due=due,priority=priority,stage=STAGES[stage],interval=interval))
    return sorted(result,key=lambda r:(-r['priority'],r['topic']))

def choose(folder,topics,index,staged=True):
    rows=plan(folder,topics)
    if not rows: raise ValueError('Нет тем')
    # Every third cycle rotates through all topics, avoiding starvation.
    row=rows[(index//3)%len(rows)] if index%3==2 else rows[index%min(2,len(rows))]
    return row['topic']+(': '+row['stage'] if staged else '')

def describe(folder,topics):
    return '\n'.join(f"{r['topic']}: {'нет оценки' if r['score'] is None else format(r['score'],'.0%')} | вопросов: {r['count']} | {'повторить' if r['due'] else 'интервал '+str(r['interval'])+' дн.'} | {r['stage']}" for r in plan(folder,topics)) or 'Нет данных'
