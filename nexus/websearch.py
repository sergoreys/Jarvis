"""Opt-in public web search via DuckDuckGo HTML, no API key."""
from urllib.request import Request, urlopen
from urllib.parse import urlencode, urlparse, parse_qs
from html.parser import HTMLParser
import re
class Results(HTMLParser):
    def __init__(self): super().__init__(); self.rows=[]; self.kind=None; self.buf=[]; self.url=''
    def handle_starttag(self,tag,attrs):
        a=dict(attrs); cls=a.get('class','').split()
        if tag=='a' and 'result__a' in cls:
            self.kind='title'; self.buf=[]; self.url=a.get('href','')
        elif 'result__snippet' in cls: self.kind='snippet'; self.buf=[]
    def handle_data(self,data):
        if self.kind: self.buf.append(data)
    def handle_endtag(self,tag):
        if tag=='a' and self.kind=='title':
            u=self.url; u=parse_qs(urlparse(u).query).get('uddg',[u])[0]
            if urlparse(u).scheme in ('https','http'): self.rows.append([u,' '.join(self.buf),''])
            self.kind=None
        elif tag in ('a','div') and self.kind=='snippet':
            if self.rows: self.rows[-1][2]=' '.join(self.buf)
            self.kind=None

def yandex_configured():
    import os
    return bool(os.environ.get('NEXUS_YANDEX_API_KEY') and os.environ.get('NEXUS_YANDEX_FOLDER_ID'))

def search_yandex(query,limit=5):
    import os, json, base64, xml.etree.ElementTree as ET
    key=os.environ.get('NEXUS_YANDEX_API_KEY'); folder=os.environ.get('NEXUS_YANDEX_FOLDER_ID')
    if not key or not folder:
        raise RuntimeError('Для Яндекса требуется настроенный API')
    payload={'query':{'searchType':'SEARCH_TYPE_RU','queryText':query},'folderId':folder,'responseFormat':'FORMAT_XML'}
    req=Request('https://searchapi.api.cloud.yandex.net/v2/web/search',data=json.dumps(payload).encode(),headers={'Authorization':'Api-Key '+key,'Content-Type':'application/json'})
    with urlopen(req,timeout=8) as r: response=json.loads(r.read(4_000_000))
    root=ET.fromstring(base64.b64decode(response['rawData']))
    rows=[]
    for doc in root.findall('.//doc'):
        url=doc.findtext('url',''); title=''.join(doc.find('title').itertext()) if doc.find('title') is not None else url
        if urlparse(url).scheme in ('http','https'): rows.append([url,title,' '.join(''.join(x.itertext()) for x in doc.findall('.//passage'))])
    return rows[:limit]

def search(query,limit=5):
    from .browser_engine import search as browser_search
    try: return browser_search(query,limit)
    except Exception: pass
    if yandex_configured():
        try:
            rows=search_yandex(query,limit)
            if rows:return rows
        except Exception:
            pass # no credentials in logs
    url='https://html.duckduckgo.com/html/?'+urlencode({'q':query})
    with urlopen(Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=8) as r: body=r.read(1000000).decode('utf-8','replace')
    p=Results(); p.feed(body)
    if not p.rows: raise RuntimeError('Поиск не вернул результатов (возможна блокировка сервиса).')
    return p.rows[:limit]

def answer(query):
    return 'Результаты интернет-поиска (выдержки, не проверенные факты):\n\n'+'\n\n'.join(f'{t}\n{s}\n{u}' for u,t,s in search(query))
