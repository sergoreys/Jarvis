"""Conservative automatic admission: independently computed arithmetic only."""
import re, operator, json
from pathlib import Path
from .cancellation import check
from .teacher_engine import parse
from .json_import import import_files
OPS={'+':operator.add,'-':operator.sub,'*':operator.mul,'×':operator.mul}
def verified(q,a):
    m=re.fullmatch(r'\s*(?:Сколько будет\s+)?(-?\d{1,6})\s*([+*×-])\s*(-?\d{1,6})\s*[?=]?\s*',q,re.I)
    if not m or not re.fullmatch(r'-?\d{1,13}[.]?',a.strip()): return False
    x,op,y=m.groups(); return OPS[op](int(x),int(y))==int(a.strip().rstrip('.'))
def admit(home,root,stop=None,report=lambda s:None):
    pending=Path(home)/'teacher_review'; accepted=0
    for p in sorted(pending.glob('dialogue_*.json')):
        check(stop)
        if p.stat().st_size>500000:continue
        rows=parse(p.read_text(encoding='utf-8'))
        if not all(verified(q,a) for q,a in rows):continue
        report(import_files(root,[p],stop)); check(stop)
        dest=pending/'verified'; dest.mkdir(exist_ok=True)
        p.replace(dest/p.name)
        source=p.with_suffix('.source')
        if source.exists():source.replace(dest/source.name)
        accepted+=len(rows)
    return accepted
