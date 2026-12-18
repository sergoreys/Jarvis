"""Bounded public API collection; source text is data, never executable."""
import json, hashlib, time, html, re
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request,urlopen
from xml.etree import ElementTree as ET
from .cancellation import check, network_call

def fetch(url,stop):
    def run():
        with urlopen(Request(url,headers={'User-Agent':'NEXUS educational client','Accept':'application/json, application/atom+xml'}),timeout=15) as r:
            data=r.read(2_000_001)
        if len(data)>2_000_000: raise ValueError('Ответ слишком велик')
        return data
    return network_call(run,stop,20)

def records(source,topic,stop=None):
    if source=='arxiv':
        raw=fetch('https://export.arxiv.org/api/query?'+urlencode({'search_query':'all:'+topic,'max_results':3}),stop)
        ns={'a':'http://www.w3.org/2005/Atom'}
        for e in ET.fromstring(raw).findall('a:entry',ns):
            yield e.findtext('a:id','',ns),e.findtext('a:title','',ns),e.findtext('a:summary','',ns)
    elif source=='github':
        data=json.loads(fetch('https://api.github.com/search/repositories?'+urlencode({'q':topic,'per_page':3}),stop))
        for r in data.get('items',[]):yield r['html_url'],r['full_name'],r.get('description') or ''
    elif source=='stackexchange':
        data=json.loads(fetch('https://api.stackexchange.com/2.3/search/advanced?'+urlencode({'site':'stackoverflow','q':topic,'pagesize':3,'filter':'withbody'}),stop))
        for r in data.get('items',[]):yield r['link'],html.unescape(r['title']),html.unescape(re.sub('<[^>]+>',' ',r.get('body','')))
    elif source=='microsoft':
        data=json.loads(fetch('https://learn.microsoft.com/api/search?'+urlencode({'search':topic,'locale':'en-us','$top':3}),stop))
        for r in data.get('results',[]):yield r['url'],r['title'],r.get('description','')

def cycle(home,root,store,topic,stop=None,report=lambda s:None):
    home=Path(home); p=home/'extra_sources.json'; now=time.time()
    try: state=json.loads(p.read_text(encoding='utf-8'))
    except (OSError,ValueError):state={}
    if now<state.get('next',0):return 0
    i=int(state.get('index',0)); source=('arxiv','github','stackexchange','microsoft')[i%4]
    p.write_text(json.dumps({'index':i+1,'next':now+300}),encoding='utf-8')
    folder=Path(root)/'external_sources'; folder.mkdir(parents=True,exist_ok=True); count=0
    for url,title,body in records(source,topic,stop):
        check(stop)
        if not url.startswith('https://') or not body.strip():continue
        target=folder/(hashlib.sha256(url.encode()).hexdigest()+'.txt')
        if target.exists():continue
        text=f'{title}\nИсточник: {url}\n\n{body[:20000]}'
        tmp=target.with_suffix('.tmp'); tmp.write_text(text,encoding='utf-8'); store.add(url,text); tmp.replace(target); count+=1
    report(f'{source}: добавлено {count} материалов'); return count

def dataset_cycle(home,root,spec,stop=None,report=lambda s:None):
    from .hf_datasets import download
    dataset,config,split=(s.strip() for s in spec.split('|'))
    if not all((dataset,config,split)):raise ValueError('Укажите dataset | config | split')
    p=Path(home)/'hf_auto_cursor.json'
    try: state=json.loads(p.read_text(encoding='utf-8'))
    except (OSError,ValueError):state={}
    offset=int(state.get(spec,0)); result=download(root,dataset,config,split,offset,100,stop,report)
    match=re.search(r'следующее смещение: (\d+)',result)
    if match:
        state[spec]=int(match.group(1)); tmp=p.with_suffix('.tmp'); tmp.write_text(json.dumps(state),encoding='utf-8'); tmp.replace(p)
    return result
