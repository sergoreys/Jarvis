"""Optional Russian-language search providers, bounded fallback and safe diagnostics."""
import os,json,time
from urllib.request import Request,urlopen
from urllib.parse import urlencode,urlparse
from .cancellation import network_call,Cancelled,check
from .internet_engine import record

COOLDOWN={}
def brave(query,limit=8):
    key=os.environ['NEXUS_BRAVE_API_KEY']
    url='https://api.search.brave.com/res/v1/web/search?'+urlencode(dict(q=query,search_lang='ru',count=min(20,limit)))
    with urlopen(Request(url,headers={'Accept':'application/json','X-Subscription-Token':key}),timeout=10) as r: obj=json.loads(r.read(2_000_000))
    return [[x.get('url',''),x.get('title',''),x.get('description','')] for x in obj.get('web',{}).get('results',[])]

def bing(query,limit=8):
    url='https://serpapi.com/search.json?'+urlencode(dict(engine='bing',q=query,mkt='ru-RU',api_key=os.environ['NEXUS_SERPAPI_KEY']))
    with urlopen(Request(url),timeout=10) as r: obj=json.loads(r.read(2_000_000))
    if obj.get('error'): raise RuntimeError('API error')
    return [[x.get('link',''),x.get('title',''),x.get('snippet','')] for x in obj.get('organic_results',[])]

def duck(query,limit=8):
    from .websearch import Results
    url='https://html.duckduckgo.com/html/?'+urlencode(dict(q=query,kl='ru-ru'))
    with urlopen(Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=8) as r: body=r.read(1_000_000).decode('utf-8','replace')
    p=Results(); p.feed(body); return p.rows[:limit]

def status():
    return [("Google (Edge)", True), ("SearXNG", bool(os.environ.get("JARVIS_SEARXNG_URL"))), ("Яндекс (браузер)", True), ("Яндекс API", bool(os.environ.get("NEXUS_YANDEX_API_KEY") and os.environ.get("NEXUS_YANDEX_FOLDER_ID"))), ("Google / SerpAPI", bool(os.environ.get("NEXUS_SERPAPI_KEY"))), ("Bing / SerpAPI", bool(os.environ.get("NEXUS_SERPAPI_KEY"))), ("Brave", bool(os.environ.get("NEXUS_BRAVE_API_KEY"))), ("DuckDuckGo RU", True), ("Wikimedia", True)]

def discover(root,topic,query,stop,report):
    from .keyless_search import google, searx
    providers=[]
    if os.environ.get("JARVIS_SEARXNG_URL"): providers.append(("SearXNG",searx))
    if not os.environ.get("NEXUS_SERPAPI_KEY"): providers.append(("Google (Edge)",google))
    if os.environ.get('NEXUS_BRAVE_API_KEY'): providers.append(('Brave',brave))
    if os.environ.get('NEXUS_SERPAPI_KEY'): providers.append(('Bing / SerpAPI',bing))
    providers.append(('DuckDuckGo RU',duck))
    seen=set()
    for label,fn in providers:
        check(stop)
        if time.monotonic()<COOLDOWN.get(label,0): continue
        try:
            rows=network_call(lambda:fn(query,8),stop,timeout=13)
            valid=[]
            for url,title,snippet in rows[:8]:
                p=urlparse(url)
                if p.scheme!='https' or not p.hostname or p.username or url in seen: continue
                seen.add(url); valid.append((url,title,snippet))
            record(root,topic,query,label,'результаты',len(valid)); report(f'{label}: {len(valid)} результатов')
            COOLDOWN[label]=time.monotonic()+(60 if valid else 300)
            yield from valid
        except Cancelled: raise
        except Exception:
            COOLDOWN[label]=time.monotonic()+300
            record(root,topic,query,label,'недоступен'); report(label+': недоступен, пауза 5 минут')
