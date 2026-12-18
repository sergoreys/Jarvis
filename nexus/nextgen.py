"""Optional local models and bounded research tools."""
import ast, operator, json, re, threading
from urllib.request import Request, urlopen
from pathlib import Path

def calculate(expression):
    if len(expression)>200: raise ValueError('Expression too long')
    ops={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv,ast.Mod:operator.mod}
    def visit(n):
        if isinstance(n,ast.Constant) and type(n.value) in (int,float): return n.value
        if isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.UAdd,ast.USub)): return visit(n.operand)*(-1 if isinstance(n.op,ast.USub) else 1)
        if isinstance(n,ast.BinOp) and type(n.op) in ops:
            v=ops[type(n.op)](visit(n.left),visit(n.right))
            if abs(v)>1e100: raise ValueError('Result too large')
            return v
        raise ValueError('Only arithmetic is allowed')
    return visit(ast.parse(expression,mode='eval').body)

def local_chat(model,prompt,image=None):
    import base64
    message={'role':'user','content':prompt}
    if image:
        p=Path(image)
        if p.stat().st_size>10_000_000: raise ValueError('Image exceeds 10 MB')
        message['images']=[base64.b64encode(p.read_bytes()).decode('ascii')]
    payload={'model':model,'messages':[message],'stream':False,'options':{'num_predict':512}}
    req=Request('http://127.0.0.1:11434/api/chat',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json'})
    with urlopen(req,timeout=180) as r: return json.loads(r.read(2_000_000))['message']['content']

def compare(query,hits):
    from .assist import summarize
    sources=len({s for s,b in hits if b.strip()})
    return f'Источников: {sources}. Совпадение источников не доказывает истинность.\n'+summarize(query,hits)

def collect(query,allowed,store):
    from .websearch import search
    from .knowledge import fetch_page
    from urllib.parse import urlparse
    from urllib.robotparser import RobotFileParser
    count=0
    for url,_,_ in search(query,5):
        p=urlparse(url)
        if p.scheme!='https' or p.hostname not in allowed: continue
        robots=RobotFileParser(p.scheme+'://'+p.netloc+'/robots.txt')
        try:
            robots.parse(fetch_page(robots.url).splitlines())
            if not robots.can_fetch('NexusAI',url): continue
            body=fetch_page(url)
            if body.strip(): store.add(url,body); count+=1
        except Exception: continue
    return f'Добавлено в базу знаний (не в веса): {count}'

def attach(app,menu,task):
    from tkinter import simpledialog,filedialog,messagebox
    from .gui import CONFIG_PATH
    def settings():
        cfg=json.loads(CONFIG_PATH.read_text(encoding='utf-8'))
        model=simpledialog.askstring('Локальная модель','Имя модели Ollama; пусто = собственная нейросеть',initialvalue=cfg.get('ollama_model',''))
        if model is not None:
            cfg['ollama_model']=model.strip(); CONFIG_PATH.write_text(json.dumps(cfg,ensure_ascii=False,indent=2),encoding='utf-8')
    def vision():
        p=filedialog.askopenfilename(filetypes=[('Images','*.png *.jpg *.jpeg')]);
        if not p:return
        m=simpledialog.askstring('Vision','Имя установленной мультимодальной модели Ollama')
        if m:task(lambda:local_chat(m,'Опиши изображение по-русски.',p))
    def gather():
        q=simpledialog.askstring('Сбор знаний','Тема поиска');
        if not q:return
        domains=simpledialog.askstring('Разрешенные сайты','Точные домены через запятую');
        if domains:task(lambda:collect(q,{x.strip().lower() for x in domains.split(',')},app.store))
    def calc():
        q=simpledialog.askstring('Калькулятор','Арифметическое выражение')
        if q:task(lambda:str(calculate(q)))
    def facts():
        q=simpledialog.askstring('Сопоставление','Вопрос')
        if q:task(lambda:compare(q,app.store.search(q,10)))
    for label,fn in [('Локальная модель Ollama',settings),('Анализ изображения (Ollama)',vision),('Сбор знаний по теме',gather),('Сопоставить источники',facts),('Калькулятор',calc)]:menu.add_command(label=label,command=fn)
