"""Export reviewed teacher pairs; deterministic, question-disjoint split."""
import hashlib
import json
from pathlib import Path
from .teacher_engine import normalize,parse
from .sft import pairs,split_pairs
from .stability import atomic_json

def export_reviewed(data,dest,confirmed=False):
    if not confirmed: raise ValueError('Подтвердите права на материалы и ручную проверку')
    folder=Path(data)/'teacher_approved'
    if folder.is_symlink(): raise ValueError('Нужна обычная папка утверждённых диалогов')
    groups={}
    files=list(sorted(p for p in folder.glob('*.txt') if p.is_file() and not p.is_symlink()))
    if len(files)>1000 or sum(p.stat().st_size for p in files)>16_000_000: raise ValueError('Слишком большой корпус; выберите меньший')
    for q,a in pairs(folder,selected_paths=files):
        k=normalize(q); groups.setdefault(k,{}).setdefault(' '.join(a.split()),(q,a))
    conflicts=sum(len(v)>1 for v in groups.values())
    clean=[next(iter(v.values())) for v in groups.values() if len(v)==1]
    if len(clean)>2000: raise ValueError('Максимум 2000 утверждённых вопросов')
    rows=parse(json.dumps([{'question':q,'answer':a} for q,a in clean],ensure_ascii=False))
    train,val=split_pairs(rows)
    dest=Path(dest)
    if dest.exists() or dest.is_symlink(): raise FileExistsError('Выберите новый JSON-файл')
    payload={'format':'nexus-adapter-data-v1','train':[dict(question=q,answer=a) for q,a in train],
             'validation':[dict(question=q,answer=a) for q,a in val],'conflicts_excluded':conflicts}
    atomic_json(dest,payload)
    return f'Датасет: {dest}\nОбучение: {len(train)}; проверка: {len(val)}; исключено конфликтов: {conflicts}.'

def read_dataset(path):
    path=Path(path)
    if not path.is_file() or path.stat().st_size>16_000_000: raise ValueError('Недопустимый датасет')
    raw=path.read_bytes(); obj=json.loads(raw)
    if obj.get('format')!='nexus-adapter-data-v1': raise ValueError('Экспортируйте датасет из NEXUS')
    train=parse(json.dumps(obj['train'],ensure_ascii=False)); val=parse(json.dumps(obj['validation'],ensure_ascii=False))
    if len(train)<4 or len(val)<1 or len(train)+len(val)>2000: raise ValueError('Недопустимый объём датасета')
    if {normalize(q) for q,a in train}&{normalize(q) for q,a in val}: raise ValueError('Пересечение обучающих и проверочных вопросов')
    return train,val,hashlib.sha256(raw).hexdigest()
