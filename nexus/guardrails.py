"""Opt-in storage budget and auditable evaluation history."""
import json, math
from pathlib import Path
from .storage_manager import folder, entries, BACKUP, CACHE, safe, inventory, remove_files

def budget_cleanup(root, limit_bytes):
    if type(limit_bytes) is not int or limit_bytes <= 0:
        raise ValueError('Некорректный лимит')
    total=sum(r['bytes'] for r in inventory(root)); candidates=[]
    for level in range(6):
        p=folder(root,level)
        candidates.extend(entries(p,'token_cache_v1',CACHE))
        if safe(p/'latest.pt') and (p/'latest.pt').is_file():
            copies=sorted((f for f in entries(p,'backups',BACKUP) if f.name!='previous.pt'),key=lambda f:(f.stat().st_mtime_ns,f.name))
            candidates.extend(copies[:-1])
    count=freed=0
    for f in sorted(candidates,key=lambda f:(f.parent.name!='token_cache_v1',f.stat().st_mtime_ns)):
        if total-freed<=limit_bytes: break
        n,b=remove_files([f]); count+=n; freed+=b
    return count,freed,max(0,total-freed-limit_bytes)

def history(folder_path):
    p=Path(folder_path)/'evaluation.jsonl'; rows=[]
    if not p.is_file(): return rows
    with p.open(encoding='utf-8') as f:
        for line in f:
            try:
                x=json.loads(line); a=x['before']; b=x.get('after'); t=float(x['timestamp'])
                if not math.isfinite(t): continue
                if not isinstance(a,dict) or not 0<=a['correct']<=a['total'] or a['total']<=0: continue
                if b is not None and (not 0<=b['correct']<=b['total'] or b['total']<=0): continue
                rows.append((t,a['correct'],a['total'],None if b is None else b['correct'],None if b is None else b['total'],x.get('accepted')))
            except (ValueError,TypeError,KeyError): continue
    return rows

def history_text(path):
    from datetime import datetime
    rows=history(path); lines=[]
    for t,a,n,b,m,accepted in rows[-100:]:
        try: stamp=datetime.fromtimestamp(t).strftime('%Y-%m-%d %H:%M')
        except (ValueError,OverflowError,OSError): continue
        lines.append(f'{stamp} | {a}/{n}'+(f' → {b}/{m} | '+('тест пройден' if accepted is True else 'отклонён' if accepted is False else 'не определено') if b is not None else ' | измерение'))
    return '\n'.join(lines) or 'Нет измерений'
