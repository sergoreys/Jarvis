"""Local research archive; saved reports are evidence, not verified facts."""
from contextlib import closing
from pathlib import Path
import sqlite3, hashlib
from datetime import datetime, timezone


def connect(root):
    p=Path(root); p.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(p/'research_archive.sqlite3')
    db.execute('CREATE TABLE IF NOT EXISTS reports (id TEXT PRIMARY KEY, topic TEXT, report TEXT, created TEXT)')
    return db


def save(root,topic,report):
    if not topic.strip() or not report.strip() or len(topic)>500 or len(report)>30000: raise ValueError('Некорректный отчёт')
    key=hashlib.sha256((topic+'\0'+report).encode()).hexdigest()[:20]
    with closing(connect(root)) as db, db:
        db.execute('INSERT OR IGNORE INTO reports VALUES (?,?,?,?)',(key,topic,report,datetime.now(timezone.utc).isoformat()))
        db.execute('DELETE FROM reports WHERE id IN (SELECT id FROM reports ORDER BY created DESC,id DESC LIMIT -1 OFFSET 500)')
    return key


def command(root,query,history):
    q=query.strip(); low=q.casefold()
    if low=='сохрани исследование':
        h=list(history)
        if len(h)<2 or h[-1][0]!='NEXUS' or h[-2][0]!='Вы': return 'Нет предыдущего исследования.'
        from .research import requested
        topic,report=h[-2][1],h[-1][1]
        from .reverification import PREFIX, target
        if topic.strip().casefold().startswith(PREFIX):
            try: old=target(root,topic)
            except ValueError: return 'Исходное исследование не найдено.'
            if not report.startswith('Повторная проверка '+old[0]+' '): return 'Нет завершённой повторной проверки.'
            topic=old[1]
        if not requested(topic) or '\n\nВыдержки поиска (полные страницы не проверены):\n' not in report: return 'Нет предыдущего отчёта с источниками.'
        return 'Исследование сохранено как непроверенный отчёт: '+save(root,topic[:500],report)
    if low.startswith('найди в архиве:'):
        from .archive_retrieval import related_reports
        rows=related_reports(root,q.split(':',1)[1])
        return '\n'.join(f"{r['id']} | {r['topic']} | {r['created']} | непроверено"+(' | требуется повторная проверка' if r['review_due'] else '') for r in rows) or 'Подходящих исследований нет.'
    if low=='архив исследований':
        with closing(connect(root)) as db:
            rows=db.execute('SELECT id,topic,created FROM reports ORDER BY created DESC LIMIT 30').fetchall()
        return '\n'.join(f'{i} | {t} | {d}' for i,t,d in rows) or 'Архив пуст.'
    for prefix,delete in [('открой исследование:',False),('удали исследование:',True)]:
        if low.startswith(prefix):
            key=q[len(prefix):].strip()
            with closing(connect(root)) as db, db:
                if delete: return 'Удалено.' if db.execute('DELETE FROM reports WHERE id=?',(key,)).rowcount else 'Не найдено.'
                row=db.execute('SELECT report,created FROM reports WHERE id=?',(key,)).fetchone()
                return 'Архивный непроверенный отчёт от '+row[1]+'\n'+row[0] if row else 'Не найдено.'
    return None
