import sqlite3, re
from contextlib import contextmanager
from pathlib import Path
from urllib.request import urlopen, Request
from urllib.parse import urlparse
from html.parser import HTMLParser

@contextmanager
def connection(path):
    c=sqlite3.connect(path)
    try:
        with c:yield c
    finally:c.close()

class Store:
    def __init__(self, path):
        self.path = str(path)
        from .vector_index import VectorIndex
        self.vector_index=VectorIndex()
        with connection(self.path) as c:
            c.execute('CREATE TABLE IF NOT EXISTS docs(source TEXT, body TEXT)')
            try:
                c.execute("CREATE VIRTUAL TABLE IF NOT EXISTS docs_fts USING fts5(source UNINDEXED, body)")
                c.execute("CREATE TABLE IF NOT EXISTS search_meta(version INTEGER)")
                if not c.execute("SELECT 1 FROM search_meta WHERE version=1").fetchone():
                    c.execute("DELETE FROM docs_fts")
                    c.execute("INSERT INTO docs_fts SELECT source,body FROM docs")
                    c.execute("INSERT INTO search_meta VALUES (1)")
            except sqlite3.OperationalError: pass
            c.execute('CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY, question TEXT, answer TEXT)')
    def add(self, source, body):
        chunks = [body[i:i+1000] for i in range(0,len(body),800)]
        with connection(self.path) as c:
            c.execute('DELETE FROM docs WHERE source=?',(source,))
            c.executemany('INSERT INTO docs VALUES (?,?)',[(source,x) for x in chunks])
            if c.execute("SELECT 1 FROM sqlite_master WHERE name='docs_fts'").fetchone():
                c.execute('DELETE FROM docs_fts WHERE source=?',(source,))
                c.executemany('INSERT INTO docs_fts VALUES (?,?)',[(source,x) for x in chunks])
    def search(self, query, limit=3):
        words=set(re.findall(r'\w{3,}',query.lower()))
        with connection(self.path) as c:
            rows=[]
            if words:
                try:
                    rows=c.execute('SELECT source,body FROM docs_fts WHERE docs_fts MATCH ? ORDER BY rank LIMIT ?', (' OR '.join('"'+w+'"' for w in sorted(words)[:40]),max(100,limit*10))).fetchall()
                except sqlite3.OperationalError: pass
            candidates=c.execute("SELECT source,body FROM docs ORDER BY rowid DESC LIMIT 10000").fetchall()
            rows=list(dict.fromkeys(rows+self.vector_index.search(candidates,query,max(10,limit*3))))
        from .semantic import scorer
        score=scorer(query)
        scored=[(len(words & set(re.findall(r'\w{3,}',b.lower()))) + score(b),s,b) for s,b in rows]
        from .smart_intelligence import distinct_hits
        return distinct_hits([(s,b) for n,s,b in sorted(scored,reverse=True) if n>=0.15],limit) if limit>0 else []
    def remember(self,q,a):
        with connection(self.path) as c: c.execute('INSERT INTO history(question,answer) VALUES (?,?)',(q,a))
    def history(self,limit=20):
        with connection(self.path) as c: return c.execute('SELECT question,answer FROM history ORDER BY id DESC LIMIT ?',(limit,)).fetchall()[::-1]

def read_document(path):
    p=Path(path); ext=p.suffix.lower()
    if ext in ('.txt','.md'): return __import__('nexus.corpus',fromlist=['read_text']).read_text(p)
    if ext=='.pdf':
        from pypdf import PdfReader
        return '\n'.join(x.extract_text() or '' for x in PdfReader(p).pages)
    if ext=='.docx':
        from docx import Document
        d=Document(p); return '\n'.join([x.text for x in d.paragraphs]+[' | '.join(c.text for c in r.cells) for t in d.tables for r in t.rows])
    if ext=='.xlsx':
        from openpyxl import load_workbook
        w=load_workbook(p,read_only=True,data_only=True)
        try: return '\n'.join(s.title+'\n'+'\n'.join(' | '.join(str(v) if v is not None else '' for v in r) for r in s.values) for s in w)
        finally: w.close()
    raise ValueError('Неподдерживаемый формат')

class TextHTML(HTMLParser):
    def __init__(self): super().__init__(); self.parts=[]; self.skip=0
    def handle_starttag(self,tag,attrs):
        if tag in ('script','style'): self.skip+=1
    def handle_endtag(self,tag):
        if tag in ('script','style'): self.skip=max(0,self.skip-1)
    def handle_data(self,data):
        if not self.skip and data.strip(): self.parts.append(data.strip())

def fetch_page(url):
    if urlparse(url).scheme not in ('http','https'): raise ValueError('Только HTTP/HTTPS')
    with urlopen(Request(url,headers={'User-Agent':'NexusAI/2.0'}),timeout=15) as r:
        if r.headers.get_content_type() not in ('text/html','text/plain'): raise ValueError('Только HTML или текст')
        data=r.read(2_000_001)
        if len(data)>2_000_000: raise ValueError('Страница слишком большая')
        body=data.decode(r.headers.get_content_charset() or 'utf-8',errors='replace')
    parser=TextHTML(); parser.feed(body); return '\n'.join(parser.parts)
