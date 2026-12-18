"""Conservative promotion advice; never changes configuration or weights."""
import json, math
from .intelligence_profiles import slot, recommend, RAM
from .evaluation_engine import CASES

def assess(root, level, ram, threads, cuda, available_gb):
    target=level+1
    def result(reason, ready=False):
        return dict(ready=ready,target=target,reason=reason)
    if level>=5:return result('Достигнут максимальный уровень.')
    if target>recommend(ram,threads,cuda):return result('Следующий уровень превышает рекомендуемые возможности компьютера.')
    if available_gb<1:return result('Недостаточно свободной оперативной памяти (менее 1 ГБ).')
    folder=slot(root,level); ck=folder/'latest.pt'; history=folder/'evaluation.jsonl'
    if not ck.is_file() or not history.is_file():return result('Сначала обучите и оцените текущую модель.')
    # Only explicit evaluations after checkpoint publication count. Training records
    # can precede a failed or cancelled checkpoint save.
    stamp=ck.stat().st_mtime
    latest=None
    with history.open(encoding='utf-8') as f:
        for line in f:
            try:
                r=json.loads(line)
                if r.get('after') is None and r.get('accepted') is None and float(r['timestamp'])>=stamp:
                    latest=r['before']
            except (ValueError,TypeError,KeyError,AttributeError):continue
    if not isinstance(latest,dict):return result('Нужна свежая оценка сохранённых весов.')
    rows=latest.get('rows',[])
    if not isinstance(rows,list) or len(rows)!=len(CASES) or any(not isinstance(r,dict) or r.get('question')!=c[1] or r.get('expected')!=c[2] or type(r.get('passed')) is not bool for r,c in zip(rows,CASES)):
        return result('Неполная или несовместимая оценка.')
    correct=sum(r['passed'] for r in rows)
    if correct<8 or any(not any(r['passed'] for r,c in zip(rows,CASES) if c[0]==category) for category in {c[0] for c in CASES}):
        return result(f'Оценка {correct}/10. Нужно минимум 8/10 и хотя бы один верный ответ в каждой категории.')
    return result(f'Оценка {correct}/10. Можно попробовать уровень {target}. Ориентир ОЗУ: {RAM[target-1]} ГБ. Новая архитектура требует отдельного обучения.',True)
