"""Bounded downloads of known Piper voice pairs; local integrity manifest."""
import hashlib, json, shutil, tempfile, urllib.request
from pathlib import Path

VOICES={'ru_RU-irina-medium':'Русский — Ирина (женский)', 'ru_RU-dmitri-medium':'Русский — Дмитрий (мужской)', 'ru_RU-denis-medium':'Русский — Денис (мужской)'}
BASE='https://huggingface.co/rhasspy/piper-voices/resolve/main/'
LIMIT=200*1024*1024

def folder(root,name):
    if name not in VOICES: raise ValueError('Неизвестный голос')
    p=Path(root)/name
    if p.is_symlink(): raise ValueError('Символьная ссылка запрещена')
    return p

def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
    return h.hexdigest()

def verify(root,name):
    p=folder(root,name)
    try:
        manifest=json.loads((p/'manifest.json').read_text(encoding='utf-8'))
        return all((p/f).is_file() and not (p/f).is_symlink() and (p/f).stat().st_size>0 and digest(p/f)==manifest[f] for f in (name+'.onnx',name+'.onnx.json'))
    except (OSError,ValueError,KeyError,TypeError):return False

def install(root,name,progress=lambda s:None):
    p=folder(root,name); root=p.parent; root.mkdir(parents=True,exist_ok=True)
    if verify(root,name):return p/(name+'.onnx')
    if p.exists():raise ValueError('Повреждённый голос: сначала удалите его через менеджер')
    if shutil.disk_usage(root).free<LIMIT+10*1024*1024:raise OSError('Недостаточно места на диске')
    lang,voice,quality=name.split('-'); url=BASE+f'ru/{lang}/{voice}/{quality}/'
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        stage=Path(tmp)/name; stage.mkdir(); manifest={}
        for suffix,limit in [('.onnx',LIMIT),('.onnx.json',1024*1024)]:
            f=name+suffix; n=0
            with urllib.request.urlopen(url+f,timeout=30) as r,(stage/f).open('wb') as out:
                total=int(r.headers.get('Content-Length') or 0)
                if total>limit:raise ValueError('Файл слишком большой')
                while chunk:=r.read(1024*1024):
                    n+=len(chunk)
                    if n>limit:raise ValueError('Файл слишком большой')
                    out.write(chunk); progress(f'{f}: {n//1024} / {total//1024 if total else "?"} КБ')
                if not n or (total and n!=total):raise ValueError('Неполная загрузка')
            manifest[f]=digest(stage/f)
        config=json.loads((stage/(name+'.onnx.json')).read_text(encoding='utf-8'))
        if not isinstance(config,dict) or not config.get('audio',{}).get('sample_rate'):raise ValueError('Некорректная конфигурация Piper')
        (stage/'manifest.json').write_text(json.dumps(manifest),encoding='utf-8'); stage.rename(p)
    return p/(name+'.onnx')

def remove(root,name,active=''):
    p=folder(root,name)
    if active and Path(active).resolve().is_relative_to(p.resolve()):raise ValueError('Сначала выберите другой голос')
    if p.exists():shutil.rmtree(p)

def report(root):
    lines=[]
    for name,label in VOICES.items():
        p=folder(root,name); size=sum(f.stat().st_size for f in p.iterdir() if f.is_file() and not f.is_symlink()) if p.is_dir() else 0
        lines.append(f'{label}: {"готов" if verify(root,name) else "повреждён" if p.exists() else "не установлен"}; {size/1048576:.1f} МБ')
    return '\n'.join(lines)
