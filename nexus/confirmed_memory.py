"""Explicit user-confirmed local facts; no automatic ingestion of model output."""
from contextlib import closing
from pathlib import Path
import sqlite3, re, unicodedata

def key_for(key):
    key=unicodedata.normalize('NFKC',key).casefold().strip()
    if not key or len(key)>120: raise ValueError('Название факта: 1–120 символов')
    return key

def command(root, query):
    m=re.fullmatch(r'\s*(запомни факт|вспомни факт|забудь факт)\s*:\s*(.*?)\s*',query,re.I|re.S)
    if not m:return None
    action,body=m.group(1).casefold(),m.group(2)
    try:
        name,sep,value=body.partition('=') if action=='запомни факт' else (body,'','')
        key=key_for(name)
        value=value.strip()
        if action=='запомни факт' and (not sep or not value or len(value)>2000):raise ValueError('Формат: Запомни факт: название = значение (до 2000 символов)')
        root=Path(root);root.mkdir(parents=True,exist_ok=True)
        with closing(sqlite3.connect(root/'confirmed_facts.sqlite3')) as db,db:
            db.execute('CREATE TABLE IF NOT EXISTS facts (key TEXT PRIMARY KEY, value TEXT NOT NULL)')
            if action in ('запомни факт','забудь факт') and db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='embeddings'").fetchone():
                db.execute('DELETE FROM embeddings WHERE key=?',(key,))
            if action=='запомни факт':
                if db.execute('SELECT 1 FROM facts WHERE key=?',(key,)).fetchone() is None and db.execute('SELECT count(*) FROM facts').fetchone()[0]>=2000:raise ValueError('Лимит 2000 фактов; удалите ненужные записи')
                db.execute('INSERT OR REPLACE INTO facts VALUES (?,?)',(key,value));return 'Сохранено со слов пользователя: '+key
            if action=='забудь факт':
                n=db.execute('DELETE FROM facts WHERE key=?',(key,)).rowcount;return 'Запись удалена из активной базы.' if n else 'Запись не найдена.'
            row=db.execute('SELECT value FROM facts WHERE key=?',(key,)).fetchone()
            return 'Со слов пользователя: '+row[0] if row else 'Запись не найдена.'
    except (ValueError,OSError,sqlite3.Error) as exc:return 'Память: '+str(exc)
