"""Shared corpus discovery, decoding and safe document names."""
import re, hashlib
from pathlib import Path

def read_text(path):
    raw=Path(path).read_bytes()
    if raw.startswith((b'\xff\xfe',b'\xfe\xff')): return raw.decode('utf-16')
    try: return raw.decode('utf-8-sig')
    except UnicodeDecodeError: pass
    # Prefer plausible Russian text, including legacy DOS and KOI8 encodings.
    common=('ст','но','то','на','ен','ов','ни','ра','ко','ро','пр','по','го','ер','ос','ть','ре','ал','ли','не')
    candidates=[]
    for enc in ('cp1251','cp866','koi8-r','cp1252'):
        try: s=raw.decode(enc)
        except UnicodeError: continue
        low=s.lower(); score=sum(low.count(x) for x in common)-sum(1 for c in s if '\u2500'<=c<='\u259f')*3
        candidates.append((score,s))
    if not candidates: raise UnicodeError('Не удалось определить кодировку')
    return max(candidates,key=lambda x:x[0])[1]

def paths(root):
    return sorted(p for p in Path(root).rglob('*') if p.is_file() and p.suffix.lower() in ('.txt','.md') and not p.is_symlink())

def name(title,key):
    clean=re.sub(r'[<>:"/\\|?*\x00-\x1f]',' ',title).strip(' .')[:100].rstrip(' .') or 'Материал'
    return f'{clean} — {key[:12]}.txt'

def category(p,root):
    return 'Самообучение' if 'self_learning' in p.relative_to(root).parts or p.name.startswith(('auto_web_','auto_wiki_')) else 'Мои файлы'

def save_import(root,title,body):
    folder=Path(root)/'imported'; folder.mkdir(parents=True,exist_ok=True)
    key=hashlib.sha256(body.encode()).hexdigest(); target=folder/name(title,key)
    if not target.exists():
        tmp=target.with_suffix('.tmp'); tmp.write_text(body,encoding='utf-8'); tmp.replace(target)
    return target
