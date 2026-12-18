"""Evidence ledger. Teacher judgments remain provisional; no automatic SFT."""
import hashlib, json, sqlite3, time
from pathlib import Path
from urllib.parse import urlsplit

def store(home, record):
    q=record['question']; a=record['answer']; verdict=record['verdict']
    if verdict not in ('supported','contradicted','insufficient'): raise ValueError('Invalid verdict')
    key=hashlib.sha256(' '.join(q.casefold().split()).encode()).hexdigest()
    sources=record.get('sources',[])
    hosts={urlsplit(s['url']).hostname.removeprefix('www.') for s in sources if urlsplit(s['url']).hostname}
    if len(hosts)<2: verdict='insufficient'
    path=Path(home)/'cognitive.sqlite3'; path.parent.mkdir(parents=True,exist_ok=True)
    with sqlite3.connect(path) as db:
        db.execute('CREATE TABLE IF NOT EXISTS observations (id INTEGER PRIMARY KEY, topic TEXT, question TEXT, answer TEXT, verdict TEXT, evidence TEXT, created REAL, UNIQUE(topic,answer,verdict,evidence))')
        db.execute('INSERT OR IGNORE INTO observations(topic,question,answer,verdict,evidence,created) VALUES(?,?,?,?,?,?)',(key,q,a,verdict,json.dumps(sources,ensure_ascii=False,sort_keys=True),time.time()))
        rows=db.execute('SELECT DISTINCT answer,verdict FROM observations WHERE topic=?',(key,)).fetchall()
    return {'verdict':verdict,'conflict':len({a for a,v in rows if v=='supported'})>1 or any(v=='contradicted' for a,v in rows),'manual_review_required':True}

def history(home,limit=50):
    path=Path(home)/'cognitive.sqlite3'
    if not path.exists(): return []
    with sqlite3.connect(path) as db:
        return db.execute('SELECT question,answer,verdict,created FROM observations ORDER BY id DESC LIMIT ?',(max(1,min(500,int(limit))),)).fetchall()

def approved_context(home, question, limit=3, max_age_days=30):
    """Only explicit human approvals, exact question match, no conflicting evidence."""
    path=Path(home)/'cognitive.sqlite3'
    if not path.exists(): return []
    key=hashlib.sha256(' '.join(question.casefold().split()).encode()).hexdigest()
    with sqlite3.connect(path) as db:
        db.execute('CREATE TABLE IF NOT EXISTS approvals (observation INTEGER PRIMARY KEY, approved REAL)')
        rows=db.execute('SELECT id,answer,verdict,evidence,created FROM observations WHERE topic=?',(key,)).fetchall()
        if any(r[2]=='contradicted' for r in rows) or len({r[1] for r in rows if r[2]=='supported'})>1:return []
        approved={r[0] for r in db.execute('SELECT observation FROM approvals')}
    return [(a,json.loads(e)) for i,a,v,e,t in rows if i in approved and v=='supported' and t>=time.time()-max_age_days*86400][:limit]

def review_rows(home):
    path=Path(home)/'cognitive.sqlite3'
    if not path.exists():return []
    with sqlite3.connect(path) as db:
        return db.execute('SELECT id,question,answer,verdict,evidence FROM observations ORDER BY id DESC LIMIT 100').fetchall()

def approve(home, observation):
    with sqlite3.connect(Path(home)/'cognitive.sqlite3') as db:
        row=db.execute('SELECT verdict FROM observations WHERE id=?',(observation,)).fetchone()
        if not row or row[0]!='supported':raise ValueError('Only supported observations can be approved')
        db.execute('CREATE TABLE IF NOT EXISTS approvals (observation INTEGER PRIMARY KEY, approved REAL)')
        db.execute('INSERT OR REPLACE INTO approvals VALUES (?,?)',(observation,time.time()))


def related_context(home, question, limit=3, max_age_days=30):
    """Conservative lexical retrieval; every result passes the existing approval gate."""
    import re
    def terms(s): return set(re.findall(r"[^\W_]{3,}",s.casefold()))
    query=terms(question)
    if not query:return []
    path=Path(home)/'cognitive.sqlite3'
    if not path.exists():return []
    with sqlite3.connect(path) as db:
        rows=db.execute('SELECT DISTINCT question FROM observations ORDER BY id DESC LIMIT 500').fetchall()
    ranked=[]
    for (q,) in rows:
        t=terms(q); overlap=len(query&t)
        score=overlap/max(1,len(query|t))
        if overlap>=2 and score>=.35:ranked.append((score,q))
    result=[]
    for _,q in sorted(ranked,reverse=True):
        for a,e in approved_context(home,q,limit,max_age_days):
            if (a,e) not in result:result.append((a,e))
        if len(result)>=limit:break
    return result[:limit]
