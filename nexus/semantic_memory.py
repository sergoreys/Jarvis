"""Optional local embeddings; no network beyond the existing local Ollama API."""
import math
from contextlib import closing
import sqlite3
from pathlib import Path

MODELS={'bge-m3','nomic-embed-text','mxbai-embed-large','all-minilm','qwen3-embedding'}
def is_embedding(name):
    return name.split(':',1)[0].split('/')[-1] in MODELS

def vector(v):
    if not isinstance(v,list) or not 1<=len(v)<=4096: raise ValueError('Invalid embedding')
    if any(type(x) not in (int,float) or not math.isfinite(x) for x in v): raise ValueError('Invalid embedding')
    norm=math.hypot(*v)
    if not norm or not math.isfinite(norm): raise ValueError('Invalid norm')
    return [x/norm for x in v]

def hybrid(root,query,model,request,lexical):
    path=Path(root)/'confirmed_facts.sqlite3'
    if not path.is_file(): return lexical
    try:
        with closing(sqlite3.connect(path)) as db, db:
            rows=db.execute('SELECT key,value FROM facts ORDER BY key LIMIT 2000').fetchall()
            db.execute('CREATE TABLE IF NOT EXISTS embeddings (model TEXT, key TEXT, digest TEXT, vec TEXT, PRIMARY KEY(model,key))')
            db.execute('DELETE FROM embeddings WHERE key NOT IN (SELECT key FROM facts)')
            db.execute('DELETE FROM embeddings WHERE model != ?', (model,))
            cached={k:(h,v) for k,h,v in db.execute('SELECT key,digest,vec FROM embeddings WHERE model=?',(model,))}
        if not rows:return lexical
        import hashlib, json
        texts={k:k+' '+v[:500] for k,v in rows}
        hashes={k:hashlib.sha256(t.encode()).hexdigest() for k,t in texts.items()}
        vectors={}
        for k,(h,v) in cached.items():
            if hashes.get(k)==h:
                try: vectors[k]=vector(json.loads(v))
                except (ValueError,TypeError): pass
        missing=[k for k,_ in rows if k not in vectors][:64]
        inputs=[query[:2000]]+[texts[k] for k in missing]
        result=request('embed',{'model':model,'input':inputs,'keep_alive':0,'truncate':True},30)['embeddings']
        if len(result)!=len(inputs):raise ValueError('Invalid batch')
        fresh=[vector(v) for v in result]; q=fresh[0]
        if any(len(v)!=len(q) for v in fresh):raise ValueError('Invalid dimensions')
        vectors.update(zip(missing,fresh[1:]))
        with closing(sqlite3.connect(path)) as db,db:
            for k in missing:
                current=db.execute('SELECT value FROM facts WHERE key=?',(k,)).fetchone()
                if current and k+' '+current[0][:500]==texts[k]:
                    db.execute('INSERT OR REPLACE INTO embeddings VALUES (?,?,?,?)',(model,k,hashes[k],json.dumps(vectors[k])))
            current=dict(db.execute('SELECT key,value FROM facts'))
        ranked=[]
        for k,v in rows:
            e=vectors.get(k)
            if current.get(k)!=v or e is None or len(e)!=len(q):continue
            score=sum(a*b for a,b in zip(q,e))
            if score>=.65:ranked.append((score,k,v))
        ranked.sort(key=lambda x:(-x[0],x[1]))
        merged={x['key']:x for x in lexical if x['key'] in current and current[x['key']][:500]==x['value']}
        for _,k,v in ranked:merged.setdefault(k,{'key':k,'value':v[:500],'source':'user'})
        return list(merged.values())[:5]
    except (OSError,ValueError,TypeError,KeyError,RuntimeError,sqlite3.Error,OverflowError,AttributeError):
        return lexical
