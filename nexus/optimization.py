"""Read-only reports; no automatic deletion or model downloads."""
import json, math
from pathlib import Path
from .adaptive_performance import memory_snapshot, fits_model

def compatibility_report():
    from .ollama_manager import inventory
    m=memory_snapshot(); g=2**30
    lines=[f"Свободная RAM: {m['ram_free']/g:.2f} ГиБ; VRAM: {m['vram_free']/g:.2f} ГиБ"]
    for name,size in inventory():
        status='предварительно подходит' if fits_model(size,m['ram_free'],m['vram_free']) else 'недостаточно памяти или неизвестный размер'
        lines.append(f'{name}: {size/g:.2f} ГиБ — {status}')
    return '\n'.join(lines+['Оценка приблизительная; контекст и размещение слоёв влияют на расход памяти.'])

def efficiency_report(folder):
    rows=[]
    try:
        with (Path(folder)/'exam_metrics.jsonl').open(encoding='utf-8') as f:
            for line in f:
                try:
                    r=json.loads(line); b,a,n,t=(float(r[k]) for k in ('before','after','total','seconds'))
                    if all(math.isfinite(x) for x in (b,a,n,t)) and 0<=b<=n and 0<=a<=n and n>0 and t>0: rows.append((100*(a-b)/n,t))
                except (ValueError,TypeError,KeyError,OverflowError): continue
    except FileNotFoundError: pass
    if not rows:return 'Нет корректных результатов независимых экзаменов.'
    seconds=sum(t for _,t in rows); gain=sum(g for g,_ in rows)
    return f'Проверенных кандидатов: {len(rows)}\nВремя циклов: {seconds/3600:.2f} ч\nСреднее изменение оценки: {gain/len(rows):+.2f} п.п.\nИзменение оценки за час: {gain*3600/seconds:+.2f} п.п./ч\nЭто результаты кандидатов, а не подтверждённый прирост принятых весов.'
