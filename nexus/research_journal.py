"""Bounded research journal: evidence is not a training corpus."""
import hashlib, sqlite3, time
from pathlib import Path
from urllib.parse import urlsplit
from .cancellation import check, network_call, Cancelled

def investigate(root, topic, search, fetch, stop=None, report=lambda s:None):
    root=Path(root); root.mkdir(parents=True,exist_ok=True)
    with sqlite3.connect(root/'research.sqlite3') as db:
        db.execute('CREATE TABLE IF NOT EXISTS evidence (digest TEXT PRIMARY KEY, url TEXT, topic TEXT, body TEXT, created REAL)')
        seen=set(); hosts=set(); added=0; linked=[]
        for query in (topic[:250], (topic+' официальная документация')[:300]):
            check(stop)
            try: rows=network_call(lambda:search(query,5),stop,timeout=25)
            except Cancelled: raise
            except Exception: continue
            for row in rows[:5]:
                check(stop)
                if not isinstance(row,(tuple,list)) or len(row)!=3: continue
                url=row[0]
                try: p=urlsplit(url)
                except (ValueError,TypeError): continue
                if p.scheme!='https' or not p.hostname or p.username or url in seen or p.hostname in hosts: continue
                seen.add(url)
                try: body=network_call(lambda:fetch(url),stop,timeout=9)
                except Cancelled: raise
                except Exception: continue
                if isinstance(body,tuple):
                    body, links=body
                    linked.extend((url,x) for x in links[:2])
                if not isinstance(body,str) or len(body.strip())<200: continue
                body=body[:2400]; digest=hashlib.sha256(' '.join(body.casefold().split()).encode()).hexdigest()
                check(stop)
                cur=db.execute('INSERT OR IGNORE INTO evidence VALUES (?,?,?,?,?)',(digest,url,topic,body,time.time()))
                db.commit(); added+=cur.rowcount; hosts.add(p.hostname)
                report('Исследование (не проверено): '+p.hostname)
                if len(hosts)>=4: break
            if len(hosts)>=4: break
        for parent,url in linked[:4]:
            check(stop)
            if url in seen or urlsplit(url).hostname!=urlsplit(parent).hostname or urlsplit(url).scheme!='https': continue
            seen.add(url)
            try: body=network_call(lambda:fetch(url),stop,timeout=9)
            except Cancelled: raise
            except Exception: continue
            if isinstance(body,tuple): body=body[0]
            if not isinstance(body,str) or len(body.strip())<200: continue
            body=body[:2400]; digest=hashlib.sha256(' '.join(body.casefold().split()).encode()).hexdigest()
            check(stop)
            cur=db.execute('INSERT OR IGNORE INTO evidence VALUES (?,?,?,?,?)',(digest,url,topic,body,time.time()))
            db.commit(); added+=cur.rowcount
            report('Связанная страница (не проверено): '+url)
        return added

def recent(root, limit=20):
    path=Path(root)/'research.sqlite3'
    if not path.exists(): return []
    with sqlite3.connect(path) as db:
        return db.execute('SELECT topic,url,created FROM evidence ORDER BY created DESC LIMIT ?', (max(1,min(100,int(limit))),)).fetchall()
