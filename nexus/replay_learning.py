"""Bounded replay of explicitly approved, current, non-conflicting facts."""
from .cognitive_memory import review_rows, approved_context

def examples(home, limit=16):
    result=[]; seen=set()
    for _,q,_,_,_ in review_rows(home):
        if q in seen: continue
        seen.add(q)
        for a,_ in approved_context(home,q,1):
            result.append('Вопрос: '+q[:500]+'\nОтвет: '+a[:1500]+'\n')
            if len(result)>=limit:return result
    return result
