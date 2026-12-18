"""Bounded local hashed character vectors, optional FAISS exact cosine index."""
import hashlib,re, threading
import numpy as np
DIM=512

def embed(text):
    a=np.zeros(DIM,dtype=np.float32)
    text=' '.join(re.findall(r'\w+',text.lower()))
    for i in range(len(text)-2):
        h=int.from_bytes(hashlib.blake2b(text[i:i+3].encode(),digest_size=4).digest(),'little')
        a[h%DIM]+=1 if h&512 else -1
    n=np.linalg.norm(a)
    return a/n if n else a

class VectorIndex:
    def __init__(self): self.lock=threading.RLock(); self.rows=None
    def search(self,rows,query,limit):
        if not rows or limit<=0:return []
        with self.lock:
            # Exact immutable row snapshot: avoids serializing/hash of corpus every query.
            if self.rows is None or rows!=self.rows:
                self.matrix=np.stack([embed(b) for _,b in rows]); self.index=None
                try:
                    import faiss
                    self.index=faiss.IndexFlatIP(DIM); self.index.add(self.matrix)
                except (ImportError,OSError,RuntimeError):pass
                self.rows=list(rows)
            q=embed(query)
            if self.index is not None:
                scores,ids=self.index.search(q[None,:],min(limit,len(rows))); pairs=zip(scores[0],ids[0])
            else:
                scores=self.matrix@q; pairs=((scores[i],i) for i in np.argsort(-scores)[:limit])
            return [rows[i] for score,i in pairs if i>=0 and score>0.15]
