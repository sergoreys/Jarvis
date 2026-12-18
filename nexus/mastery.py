"""Diagnostic priorities from explicit evaluation, not teacher agreement."""
import json
from pathlib import Path

def weak_topics(folder):
    try:
        with (Path(folder)/'evaluation.jsonl').open(encoding='utf-8') as f:
            latest=None
            for line in f:
                try:r=json.loads(line)
                except ValueError:continue
                if r.get('after') is None and r.get('accepted') is None:latest=r.get('before')
    except OSError:return []
    scores={}
    for r in (latest or {}).get('rows',[]):
        cat=r.get('category'); passed=r.get('passed')
        if not cat or not isinstance(passed,bool):continue
        n,b=scores.get(cat,(0,0)); scores[cat]=(n+1,b+int(not passed))
    return [k for k,(n,b) in sorted(scores.items(),key=lambda x:-x[1][1]/x[1][0]) if b]
