from .knowledge import connection
from pathlib import Path

def memories(store):
    with connection(store.path) as c: return c.execute("SELECT source,group_concat(body, ' ') FROM docs WHERE source LIKE 'Память пользователя:%' GROUP BY source").fetchall()

def forget(store,source):
    if not source.startswith('Память пользователя:'): raise ValueError('Можно удалить только запись памяти')
    with connection(store.path) as c:
        c.execute('DELETE FROM docs WHERE source=?',(source,))
        if c.execute("SELECT 1 FROM sqlite_master WHERE name='docs_fts'").fetchone(): c.execute('DELETE FROM docs_fts WHERE source=?',(source,))

def knowledge_map(store):
    with connection(store.path) as c: return c.execute('SELECT source,count(*) FROM docs GROUP BY source ORDER BY count(*) DESC LIMIT 200').fetchall()

def code_topic(path):
    return {'.py':'Python documentation','.cs':'C# Microsoft Learn','.cpp':'C++ reference','.js':'JavaScript MDN','.sql':'SQL documentation','.exe':'Windows PE format Microsoft Learn','.dll':'Windows PE format Microsoft Learn'}.get(Path(path).suffix.lower(),'')
