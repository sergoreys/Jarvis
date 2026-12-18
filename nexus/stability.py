"""Conservative maintenance and opt-in routing."""
from contextlib import closing
import json, shutil, sqlite3, time, os, tempfile
from pathlib import Path
from urllib.parse import urlsplit

def route(query, hits, config):
    mode=config.get('web_mode','offline')
    if mode=='online': return 'web'
    if config.get('smart_router',False):
        import re
        if re.fullmatch(r'[\d\s+*/%().-]+',query) and any(x.isdigit() for x in query): return 'calculator'
        from .smart_intelligence import complex_query, available_model
        available=available_model(config)
        if complex_query(query) and available: return 'ollama'
        if config.get('ollama_model') and not available:
            return 'memory' if hits else ('web' if mode=='auto' else 'native')
    if hits:return 'memory'
    if mode=='auto':return 'web'
    return 'ollama' if config.get('ollama_model') else 'native'

def source_signals(url):
    p=urlsplit(url); host=(p.hostname or '').lower()
    return {'host':host,'https':p.scheme=='https','institutional_hint':host.endswith(('.gov','.edu','.gov.ru')),'verified':False}

def diagnostics(root):
    root=Path(root); lines=[]
    try:
        json.loads((root/'config.json').read_text(encoding='utf-8')); lines.append('Настройки: JSON читается')
    except Exception as e:lines.append('Настройки: '+str(e))
    db=root/'knowledge.sqlite3'
    if db.is_file():
        try:
            with closing(sqlite3.connect(db.as_uri()+'?mode=ro',uri=True)) as c, c:lines.append('SQLite: '+str(c.execute('PRAGMA quick_check').fetchone()[0]))
        except Exception as e:lines.append('SQLite: '+str(e))
    lines.append(f'Свободно на диске: {shutil.disk_usage(root).free/2**30:.2f} ГБ')
    from .storage_manager import inventory
    try:lines.extend(f"Уровень {r['level']}: {r['bytes']/2**20:.1f} МБ; веса: {r['trained']}" for r in inventory(root/'checkpoints'))
    except Exception as e:lines.append('Хранилище: '+str(e))
    return '\n'.join(lines)

def backup_due(root, now=None):
    now=time.time() if now is None else now
    try:return now-float((Path(root)/'last_auto_backup').read_text())>=86400
    except (OSError,ValueError):return True

def atomic_json(path, value):
    path=Path(path); fd,name=tempfile.mkstemp(dir=path.parent,prefix=path.name+'.',suffix='.tmp')
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:json.dump(value,f,ensure_ascii=False,indent=2); f.flush(); os.fsync(f.fileno())
        os.replace(name,path)
    finally:
        if os.path.exists(name):os.unlink(name)

def auto_backup(root):
    root=Path(root)
    from .adaptive import backup
    dest=backup(root)
    atomic_json(root/'last_auto_backup',time.time())
    from .recovery import prune
    cfg=json.loads((root/'config.json').read_text(encoding='utf-8')) if (root/'config.json').exists() else {}
    if cfg.get('prune_full_backups',False): prune(root)
    return str(dest)
