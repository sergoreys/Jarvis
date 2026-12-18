"""Verified backup manifests and conservative retention."""
import hashlib, json, os, re, shutil, tempfile
from pathlib import Path
from .stability import atomic_json

def digest(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''): h.update(block)
    return h.hexdigest()

def manifest(root):
    root=Path(root); files={}
    for p in root.rglob('*'):
        if p.is_symlink(): raise ValueError('Символьная ссылка в копии')
        if p.is_file() and p!=root/'manifest.json': files[p.relative_to(root).as_posix()]=digest(p)
    return files

def seal(root):
    root=Path(root); atomic_json(root/'manifest.json',manifest(root))

def verify(root):
    try:
        root=Path(root)
        return not root.is_symlink() and json.loads((root/'manifest.json').read_text(encoding='utf-8'))==manifest(root)
    except (OSError,ValueError,TypeError): return False

def prune(root,keep=3):
    if type(keep) is not int or keep<2: raise ValueError('Минимум две копии')
    base=Path(root)/'backups'
    if not base.is_dir() or base.is_symlink(): return 0
    copies=sorted((p for p in base.iterdir() if p.is_dir() and not p.is_symlink() and re.fullmatch(r'\d{8}_\d{6}_\d{6}',p.name) and verify(p)),reverse=True)
    for p in copies[keep:]: shutil.rmtree(p)
    return max(0,len(copies)-keep)

def restore_missing(root,relative):
    root=Path(root); rel=Path(relative)
    if rel.is_absolute() or '..' in rel.parts or not rel.parts or rel.parts[0] not in ('checkpoints','config.json','autonomous.json'): raise ValueError('Недопустимый путь')
    target=root/rel
    if target.exists() or target.is_symlink(): return False
    if any(p.is_symlink() for p in target.parents): return False
    base=root/'backups'
    if not base.is_dir() or base.is_symlink(): return False
    for p in sorted(base.iterdir(),reverse=True):
        if not p.is_dir() or not verify(p) or not (p/rel).is_file(): continue
        target.parent.mkdir(parents=True,exist_ok=True)
        fd,tmp=tempfile.mkstemp(dir=target.parent); os.close(fd)
        try:
            shutil.copyfile(p/rel,tmp)
            if digest(tmp)!=digest(p/rel): raise IOError('Ошибка проверки копии')
            os.link(tmp,target)
            return True
        finally: os.unlink(tmp)
    return False
