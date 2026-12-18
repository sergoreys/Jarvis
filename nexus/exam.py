"""Fresh procedural checks, kept out of the training corpus by design."""
import random, secrets, time, json
from pathlib import Path
from .evaluation_engine import evaluate, permits

def cases(seed, count=12):
    rng=random.Random(seed); rows=[]
    for i in range(count):
        a,b=rng.sample(range(101,9999),2)
        if i%3==0: row=('Математика',f'Вычисли {a} + {b}. Ответ только числом.',str(a+b))
        elif i%3==1: row=('Математика',f'Вычисли {a} - {b}. Ответ только числом.',str(a-b))
        else: row=('Логика',f'Какое число меньше: {a} или {b}? Ответ только числом.',str(min(a,b)))
        rows.append(row)
    return tuple(rows)

def extended_cases(seed):
    rng=random.Random(seed); rows=list(cases(seed))
    for i in range(3):
        a,b=rng.sample(range(2,30),2)
        rows.append(('Программирование',f'Python: чему равно {a} * {b} % 7? Ответ только числом.',str(a*b%7)))
    words=[('высокий','низкий'),('широкий','узкий'),('горячий','холодный'),('светлый','тёмный')]
    for q,a in rng.sample(words,3): rows.append(('Русский язык',f'Назови антоним слова {q}. Ответ одним словом.',a))
    return tuple(rows)

def begin(model,tok,stop):
    seed=secrets.randbits(64); questions=extended_cases(seed)
    return questions,evaluate(model,tok,stop,questions),time.monotonic()

def finish(folder,model,tok,stop,session):
    questions,before,start=session
    after=evaluate(model,tok,stop,questions); ok=permits(before,after)
    # Store aggregate results only, never prompts or expected answers.
    row=dict(timestamp=time.time(),before=before['correct'],after=after['correct'],total=after['total'],gate_passed=ok,seconds=time.monotonic()-start)
    from .adaptive_performance import gain_per_hour
    row['gain_pp_per_hour']=gain_per_hour(row['before'],row['after'],row['total'],row['seconds'])
    with (Path(folder)/'exam_metrics.jsonl').open('a',encoding='utf-8') as f: f.write(json.dumps(row)+'\n')
    return ok
