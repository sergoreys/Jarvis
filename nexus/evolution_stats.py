"""Bounded read-only summary of actual learning logs."""
import json
from pathlib import Path

def session_stats(home):
    rows=[]
    for path in sorted((Path(home)/'evolution_history').glob('*.json'),reverse=True)[:50]:
        try:
            if path.is_symlink() or path.stat().st_size>2_000_000:continue
            data=json.loads(path.read_text(encoding='utf-8'))
            if data.get('practice') or data.get('state')!='complete':continue
            examples=data['rows']
            if not isinstance(examples,list) or not examples or len(examples)>5:continue
            if not all(isinstance(x,dict) for x in examples):continue
            rows.append((sum(x.get('passed_model_review') is True for x in examples),len(examples)))
        except (OSError,ValueError,TypeError,KeyError,AttributeError):continue
    return rows[::-1]
