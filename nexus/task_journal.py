"""Local checkpoints for explicitly requested workflows."""
import sqlite3, json, uuid, re
from pathlib import Path
from contextlib import closing, contextmanager

@contextmanager
def db(root):
    p=Path(root); p.mkdir(parents=True,exist_ok=True)
    with closing(sqlite3.connect(p/'task_journal.sqlite3',timeout=10)) as c, c:
        c.execute('CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY, plan TEXT NOT NULL, report TEXT, results TEXT NOT NULL, status TEXT NOT NULL, updated TEXT DEFAULT CURRENT_TIMESTAMP)')
        yield c

def start(root,plan):
    key=uuid.uuid4().hex
    with db(root) as c:
        c.execute('INSERT INTO jobs(id,plan,results,status) VALUES(?,?,?,?)',(key,json.dumps(plan,ensure_ascii=False),'{}','pending'))
    return key

def load(root,key):
    if not re.fullmatch('[a-f0-9]{32}',key): raise ValueError('Некорректный ID задачи')
    with db(root) as c: row=c.execute('SELECT plan,report,results,status FROM jobs WHERE id=?',(key,)).fetchone()
    if not row: raise ValueError('Задача не найдена')
    return json.loads(row[0]),row[1],json.loads(row[2]),row[3]

def save(root,key,report,results,status):
    with db(root) as c: c.execute('UPDATE jobs SET report=?,results=?,status=?,updated=CURRENT_TIMESTAMP WHERE id=?',(report,json.dumps(results,ensure_ascii=False),status,key))

def listing(root,query):
    if query.strip().lower()!='журнал задач': return None
    with db(root) as c: rows=c.execute('SELECT id,plan,status FROM jobs ORDER BY updated DESC LIMIT 30').fetchall()
    return '\n'.join(f'{k} | {s} | {json.loads(p)[0]}' for k,p,s in rows) or 'Журнал задач пуст.'

def resume_id(query):
    m=re.fullmatch(r'возобнови задачу:\s*([a-f0-9]{32})',query.strip(),re.I)
    return m.group(1).lower() if m else None
