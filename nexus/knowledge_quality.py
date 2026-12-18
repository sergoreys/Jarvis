"""Observable evidence coverage, not a truth or reputation score."""
from urllib.parse import urlsplit

def evidence_quality(sources):
    hosts=set(); snippets=set(); pages=0
    for source in sources:
        host=(urlsplit(source['url']).hostname or '').lower().removeprefix('www.')
        if host: hosts.add(host)
        snippets.add(' '.join(source['snippet'].casefold().split()))
        pages+=bool(source.get('page_excerpt'))
    return {'hosts':len(hosts),'distinct_snippets':len(snippets),'pages':pages,'count':len(sources)}

def quality_note(q):
    limited=q['hosts']<2 or q['distinct_snippets']<2
    return (f"Покрытие доказательств: хостов {q['hosts']}, различных выдержек {q['distinct_snippets']}, прочитанных фрагментов {q['pages']}. "
            + ('Недостаточное разнообразие материалов. ' if limited else 'Есть разнообразие материалов. ')
            + 'Это не оценка истинности или независимости источников.')
