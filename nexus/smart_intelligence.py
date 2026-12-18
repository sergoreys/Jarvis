"""Conservative retrieval and curriculum helpers; signals are not proof."""
import re
from urllib.parse import urlsplit
from .semantic import similarity

def normalize(text):
    return ' '.join(text.casefold().split())

def markers(text):
    return (re.findall(r'[-−]?\d+(?:[.,]\d+)?',text), bool(re.search(r'\b(?:не|нет|нельзя|not|never)\b',text,re.I)))

def distinct_hits(hits, limit):
    result=[]
    for source,body in hits:
        if any(normalize(body)==normalize(old) or (markers(body)==markers(old) and similarity(body,old)>=.94) for _,old in result):continue
        result.append((source,body))
        if len(result)>=limit:break
    return result

def conflict_hints(hits):
    return [(s,t) for i,(s,a) in enumerate(hits) for t,b in hits[i+1:] if s!=t and similarity(a,b)>=.65 and markers(a)!=markers(b)]

def source_rating(url):
    try:p=urlsplit(url); host=(p.hostname or '').lower()
    except ValueError:return 0
    if p.scheme not in ('http','https') or not host:return 0
    return int(p.scheme=='https')+int(host.endswith(('.gov','.edu','.gov.ru')))

def complex_query(query):
    return len(query)>180 or bool(re.search(r'\b(?:сравни\w*|проанализируй|объясни|докажи|почему|разработай|compare|analyze)\b',query,re.I))

def available_model(config):
    model=config.get('ollama_model')
    if not model:return False
    try:
        import psutil
        minimum=float(config.get('router_min_free_ram_gb',1))
        ram=psutil.virtual_memory().available
        if ram < max(0,minimum)*2**30: return False
        size=config.get('router_model_size_bytes')
        if size is None:
            from .ollama_manager import inventory
            size=dict(inventory()).get(model)
        if size is None: return False
        from .adaptive_performance import memory_snapshot, fits_model
        return fits_model(int(size),ram,memory_snapshot()['vram_free'])
    except (ImportError,ValueError,TypeError,OSError,RuntimeError,KeyError):return False
