"""Conservative cleanup of known checkpoint artifacts only."""
from pathlib import Path
import re,time

FILES={'latest.pt','tokenizer.json','interrupted.pt','sft_candidate.pt','tokens.pt','evaluation.jsonl','evaluation_extended.jsonl','evaluation_semantic.jsonl','evaluation_hybrid.jsonl'}
BACKUP=re.compile(r'(?:evaluation_\d+|before_sft_\d+|previous)\.pt\Z')
CACHE=re.compile(r'[0-9a-f]{64}\.pt\Z')

def safe(p):
    return not p.is_symlink() and not getattr(p,'is_junction',lambda:False)()

def folder(root,level):
    if type(level) is not int or not 0<=level<=5: raise ValueError('Недопустимый уровень')
    root=Path(root)
    p=root if level==0 else root/f'level_{level}'
    if not safe(root) or not safe(p): raise ValueError('Ссылки на каталоги не поддерживаются')
    return p

def entries(p,sub,pattern):
    d=p/sub
    if not safe(d) or not d.is_dir(): return []
    return [f for f in d.iterdir() if safe(f) and f.is_file() and pattern.fullmatch(f.name)]

def artifacts(p):
    return [p/n for n in FILES if safe(p/n) and (p/n).is_file()]+entries(p,'backups',BACKUP)+entries(p,'token_cache_v1',CACHE)

def inventory(root):
    rows=[]
    for level in range(6):
        p=folder(root,level); fs=artifacts(p)
        rows.append(dict(level=level,bytes=sum(f.stat().st_size for f in fs),trained=(p/'latest.pt').is_file(),backups=len(entries(p,'backups',BACKUP))))
    return rows

def remove_files(files):
    total=0; count=0
    for f in files:
        if safe(f) and f.is_file():
            size=f.stat().st_size; f.unlink(); total+=size; count+=1
    return count,total

def delete_level(root,level,active):
    if level==active: raise ValueError('Нельзя удалить активную модель')
    if not safe(folder(root,active)/'latest.pt') or not (folder(root,active)/'latest.pt').is_file(): raise ValueError('Сначала обучите активную модель и сохраните её веса')
    return remove_files(artifacts(folder(root,level)))

def cleanup_plan(root,keep=3,cache_days=30,now=None):
    if type(keep) is not int or keep<1 or type(cache_days) is not int or cache_days<1: raise ValueError('Некорректные параметры очистки')
    now=time.time() if now is None else now; targets=[]
    for level in range(6):
        p=folder(root,level)
        backups=sorted((f for f in entries(p,'backups',BACKUP) if f.name!='previous.pt'),key=lambda f:(f.stat().st_mtime_ns,f.name),reverse=True)
        if safe(p/'latest.pt') and (p/'latest.pt').is_file():
            targets.extend(backups[keep:])
        targets.extend(f for f in entries(p,'token_cache_v1',CACHE) if f.stat().st_mtime<now-cache_days*86400)
    return targets

def cleanup(root,keep=3,cache_days=30,now=None):
    return remove_files(cleanup_plan(root,keep,cache_days,now))

def retention_settings(config):
    def bounded(key,default,maximum):
        value=config.get(key,default)
        return value if type(value) is int and 1<=value<=maximum else default
    return bounded('storage_keep',3,100),bounded('storage_cache_days',30,365)
