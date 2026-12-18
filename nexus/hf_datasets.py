"""Bounded public Hugging Face dataset viewer client."""
import json, tempfile
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from .cancellation import check, network_call


def request(base, endpoint, params, stop=None):
    def fetch():
        url=base+endpoint+'?'+urlencode(params)
        with urlopen(Request(url,headers={'User-Agent':'NEXUS-AI/5.7.3'}),timeout=20) as r:
            raw=r.read(16*1024*1024+1)
        if len(raw)>16*1024*1024: raise ValueError('Ответ сервера слишком велик')
        return json.loads(raw)
    return network_call(fetch,stop,25)


def search(topic,stop=None):
    rows=request('https://huggingface.co','/api/datasets',{'search':topic,'limit':30},stop)
    return '\n'.join(str(r['id']) for r in rows if isinstance(r,dict) and r.get('id')) or 'Ничего не найдено'


def splits(dataset,stop=None):
    data=request('https://datasets-server.huggingface.co','/splits',{'dataset':dataset},stop)
    return '\n'.join(f"{r['config']} / {r['split']}" for r in data.get('splits',[])) or 'Нет доступных разделов'


def convert(row):
    if not isinstance(row,dict): return None
    for q,a in [('question','answer'),('prompt','response'),('instruction','output'),('input','output')]:
        if isinstance(row.get(q),str) and isinstance(row.get(a),str):
            question=row[q]
            if q=='instruction' and isinstance(row.get('input'),str) and row['input'].strip(): question+='\n'+row['input']
            return {'question':question,'answer':row[a]}
    messages=row.get('messages',row.get('conversations'))
    if isinstance(messages,list) and len(messages)==2 and all(isinstance(m,dict) for m in messages):
        u,a=messages
        if u.get('role',u.get('from')) in ('user','human') and a.get('role',a.get('from')) in ('assistant','gpt'):
            return {'question':u.get('content',u.get('value')),'answer':a.get('content',a.get('value'))}
    return None


def download(root,dataset,config,split,offset,count,stop=None,report=lambda s:None):
    from .json_import import import_files
    if not dataset.strip() or not config.strip() or not split.strip() or offset<0 or count<1: raise ValueError('Неверные параметры загрузки')
    root=Path(root); root.mkdir(parents=True,exist_ok=True)
    fetched=unsupported=0
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/'rows.jsonl'
        with path.open('w',encoding='utf-8') as f:
            while fetched<count:
                check(stop)
                data=request('https://datasets-server.huggingface.co','/rows',{'dataset':dataset,'config':config,'split':split,'offset':offset+fetched,'length':min(100,count-fetched)},stop)
                rows=data.get('rows',[])
                if not rows: break
                for item in rows:
                    check(stop); row=convert(item.get('row'))
                    if row is None: unsupported+=1
                    else: f.write(json.dumps(row,ensure_ascii=False)+'\n')
                fetched+=len(rows); report(f'Hugging Face: {fetched}/{count}')
                if offset+fetched>=data.get('num_rows_total',float('inf')): break
        check(stop)
        result=import_files(root,[path],stop)
    with (root/'hf_import_history.jsonl').open('a',encoding='utf-8') as f:
        f.write(json.dumps(dict(dataset=dataset,config=config,split=split,offset=offset,fetched=fetched,unsupported=unsupported,result=result),ensure_ascii=False)+'\n')
    return f'Источник: {dataset}\nПолучено: {fetched}; неподдерживаемых: {unsupported}; следующее смещение: {offset+fetched}\n{result}'
