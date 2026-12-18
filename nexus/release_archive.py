"""Archive trusted installers for explicit manual rollback; never executes them."""
import hashlib
import json
import shutil
import tempfile
from pathlib import Path
from datetime import datetime, timezone


def digest(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
    return h.hexdigest()


def archive(home, installer):
    src=Path(installer)
    if not src.is_file() or src.is_symlink() or src.suffix.lower()!='.exe':
        raise ValueError('Выберите доверенный EXE-установщик')
    root=Path(home)/'release_archive'; root.mkdir(parents=True,exist_ok=True)
    key=digest(src); dest=root/key
    if dest.exists():
        if digest(dest/'setup.exe')!=key: raise ValueError('Архив повреждён')
        return dest
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        stage=Path(tmp)/'release'; stage.mkdir(); shutil.copyfile(src,stage/'setup.exe')
        if digest(stage/'setup.exe')!=key: raise ValueError('Файл изменился при копировании')
        (stage/'manifest.json').write_text(json.dumps({'sha256':key,'original':src.name,'saved':datetime.now(timezone.utc).isoformat()},ensure_ascii=False),encoding='utf8')
        stage.rename(dest)
    return dest


def inventory(home):
    root=Path(home)/'release_archive'; result=[]
    for p in sorted(root.glob('*')):
        if not p.is_dir() or p.is_symlink(): continue
        try:
            m=json.loads((p/'manifest.json').read_text(encoding='utf8'))
            valid=p.name==m['sha256']==digest(p/'setup.exe')
            result.append(f"{m['saved']} | {m['original']} | {'SHA-256 OK' if valid else 'ПОВРЕЖДЁН'} | {p}")
        except (OSError,ValueError,KeyError): result.append(f'Повреждён: {p}')
    return '\n'.join(result) or 'Архив пуст'
