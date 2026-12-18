"""Downloadable offline speech recognition models."""
from pathlib import Path
import shutil, tempfile, urllib.request, zipfile
MODELS = {
 'vosk-model-small-ru-0.22': 'Русский — лёгкая (45 МБ)',
 'vosk-model-ru-0.42': 'Русский — точная (1.8 ГБ)',
 'vosk-model-ru-0.22': 'Русский — полная 0.22 (1.5 ГБ)',
 'vosk-model-small-en-us-0.15': 'Английский — лёгкая (40 МБ)',
 'vosk-model-en-us-0.22-lgraph': 'Английский — средняя (128 МБ)',
 'vosk-model-small-de-0.15': 'Немецкий (45 МБ)',
 'vosk-model-small-fr-0.22': 'Французский (41 МБ)',
 'vosk-model-small-cs-0.4-rhasspy': 'Чешский (44 МБ)',
}
DEFAULT=next(iter(MODELS))
def ready(p):
    return all((p/f).is_file() and (p/f).stat().st_size>0 for f in ('am/final.mdl','conf/model.conf','conf/mfcc.conf'))
def install(root,name,archive=None,progress=lambda s:None):
    if name not in MODELS: raise ValueError('Unknown model')
    root=Path(root); root.mkdir(parents=True,exist_ok=True)
    if ready(root/name): return
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        d=Path(tmp); z=Path(archive) if archive else d/'model.zip'
        if not archive:
            with urllib.request.urlopen('https://alphacephei.com/vosk/models/'+name+'.zip',timeout=30) as r,z.open('wb') as out:
                total=int(r.headers.get('Content-Length') or 0); n=0
                while chunk:=r.read(1024*1024):
                    out.write(chunk); n+=len(chunk); progress(f'{n//1048576} МБ / {total//1048576 if total else "?"} МБ')
        progress('Распаковка…')
        with zipfile.ZipFile(z) as f:
            for item in f.infolist():
                if not (d/item.filename).resolve().is_relative_to(d.resolve()): raise ValueError('Unsafe archive')
            f.extractall(d)
        if not ready(d/name): raise ValueError('Архив не соответствует выбранной модели')
        if (root/name).exists(): shutil.move(str(root/name),str(root/(name+'.old-'+d.name)))
        shutil.move(str(d/name),str(root/name))
