"""Filesystem operations restricted to the local training corpus."""
from pathlib import Path
import re

def checked(root, path):
    root=Path(root).resolve(); p=Path(path)
    if not p.is_absolute(): p=root/p
    resolved=p.resolve()
    if not resolved.is_relative_to(root) or any(x.is_symlink() for x in [p,*p.parents] if x!=root and x.is_relative_to(root)):
        raise ValueError('Путь вне базы знаний или символическая ссылка')
    return resolved

def valid_name(name):
    if not name or name in ('.','..') or name!=name.strip(' .') or re.search(r'[<>:"/\\|?*\x00-\x1f]',name) or re.fullmatch(r'(?i:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])',name.split('.')[0]):
        raise ValueError('Недопустимое имя')
    return name

def create_folder(root,parent,name):
    p=checked(root,parent)/valid_name(name); p.mkdir(); return p

def relocate(root,source,parent,name=None):
    src=checked(root,source); dst=checked(root,parent)/valid_name(name if name is not None else src.name)
    if src==Path(root).resolve() or dst.is_relative_to(src) or dst.exists(): raise ValueError('Недопустимое перемещение или имя уже занято')
    if src.is_file() and dst.suffix.lower()!=src.suffix.lower(): raise ValueError('Расширение файла должно сохраняться')
    return src.rename(dst)


def training_files(root, selection):
    """Resolve only selected text files, never follow links or junctions."""
    import os
    root=Path(root).resolve(); selected=checked(root,selection)
    def safe(p):
        return not p.is_symlink() and not getattr(p,'is_junction',lambda:False)() and p.resolve().is_relative_to(root)
    if selected.is_file():
        result=[selected] if safe(selected) and selected.suffix.lower() in ('.txt','.md') else []
    elif selected.is_dir():
        result=[]
        for folder,dirs,files in os.walk(selected,followlinks=False):
            dirs[:]=[d for d in dirs if safe(Path(folder)/d)]
            result.extend(p for name in files if (p:=Path(folder)/name).suffix.lower() in ('.txt','.md') and safe(p) and p.is_file())
    else: result=[]
    if not result: raise ValueError('Нет TXT/MD в выбранном источнике')
    return sorted(set(result))
