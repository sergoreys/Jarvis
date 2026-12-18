"""Optional Google results via SerpAPI; no browser automation or CAPTCHA bypass."""
import os,json
from urllib.request import Request,urlopen
from urllib.parse import urlencode,urlparse

def configured(): return bool(os.environ.get('NEXUS_SERPAPI_KEY'))
def search(query,limit=8):
    key=os.environ.get('NEXUS_SERPAPI_KEY')
    if not key: raise ValueError('Настройте NEXUS_SERPAPI_KEY')
    try:
        url='https://serpapi.com/search.json?'+urlencode({'engine':'google','q':query,'api_key':key,'hl':'ru','num':min(10,max(1,limit))})
        with urlopen(Request(url),timeout=12) as r: obj=json.loads(r.read(2_000_000))
        if obj.get('error'): raise ValueError('API error')
        return [[x['link'],x.get('title',''),x.get('snippet','')] for x in obj.get('organic_results',[]) if urlparse(x.get('link','')).scheme=='https'][:limit]
    except Exception: raise RuntimeError('Google API недоступен; проверьте ключ и квоту') from None
