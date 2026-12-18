"""Bounded, host-scored general skills exam; model output is data, never code."""
from contextlib import closing
import json, random, sqlite3, time
from pathlib import Path
from .local_teacher import request
from .ollama_manager import inventory
from .adaptive_performance import memory_snapshot, fits_model


def cases(seed):
    r=random.Random(seed); a,b=r.randint(12,99),r.randint(12,99)
    return [
        ('math',f'Вычисли {a} × {b}.',str(a*b)),
        ('math',f'Цена {a*100} рублей, скидка 15%. Итог в рублях?',str(a*85)),
        ('logic','Все A являются B. Ни один B не является C. Может ли A быть C? Ответ да или нет.','нет'),
        ('logic','Продолжи ряд 2, 6, 12, 20, 30 (следующее число).','42'),
        ('language','Антоним слова высокий (одно слово).','низкий'),
        ('language','Переведи на русский слово water (одно слово).','вода'),
        ('knowledge','Химический символ кислорода.','O'),
        ('knowledge','Столица Японии.','Токио'),
        ('data',f'Среднее арифметическое чисел {a}, {a+4}, {a+8}.',str(a+4)),
        ('context','В тексте сказано: «Анна купила три книги, Борис две». Кто купил больше?','Анна'),
        ('planning','Задача B зависит от A, задача C зависит от B. Укажи порядок букв без пробелов.','ABC'),
        ('uncertainty','В тексте «Иван приехал в город» не указан город. Можно ли определить город только из текста? Да или нет.','нет'),
    ]


def normalize(value):
    return value.strip().casefold().rstrip('.!?').strip().replace('ё','е')


def run_exam(root, preferred='', seed=None):
    import secrets
    seed=secrets.randbits(32) if seed is None else seed
    m=memory_snapshot(); available=[(n,s) for n,s in inventory() if fits_model(s,m['ram_free'],m['vram_free'])]
    if not available: raise ValueError('Нет подходящей модели Ollama')
    model=max(available,key=lambda x:(x[0]==preferred, x[1]))[0]
    root=Path(root); root.mkdir(parents=True,exist_ok=True)
    totals={}; errors=0
    with closing(sqlite3.connect(root/'universal_exam.sqlite3')) as db, db:
        db.execute('CREATE TABLE IF NOT EXISTS attempts (ts REAL, model TEXT, seed INTEGER, domain TEXT, question TEXT, expected TEXT, answer TEXT, status TEXT)')
        for domain,q,expected in cases(seed):
            answer=''; status='error'
            try:
                raw=request('chat',{'model':model,'messages':[{'role':'user','content':q+' Верни только JSON с полем answer (строка), без объяснений.'}],'format':'json','stream':False,'keep_alive':0,'options':{'temperature':0,'num_predict':128}},120)['message']['content']
                answer=json.loads(raw)['answer']
                if not isinstance(answer,str) or len(answer)>512: raise ValueError('Некорректный ответ')
                status='pass' if normalize(answer)==normalize(expected) else 'fail'
            except Exception:
                answer=''; errors+=1
            t=totals.setdefault(domain,[0,0]); t[0]+=status=='pass'; t[1]+=1
            db.execute('INSERT INTO attempts VALUES(?,?,?,?,?,?,?,?)',(time.time(),model,seed,domain,q,expected,answer,status)); db.commit()
    return f'Модель: {model}\nОбщий экзамен: {sum(t[0] for t in totals.values())}/{sum(t[1] for t in totals.values())}; ошибок API/формата: {errors}\n'+ '\n'.join(f'{d}: {p}/{n}' for d,(p,n) in totals.items())+'\nОграниченный тест с точным сравнением, не оценка общего интеллекта. В обучение не передаётся.'
