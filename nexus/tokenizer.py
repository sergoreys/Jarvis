import json
from .cancellation import check

class CharTokenizer:
    """Простой символьный токенизатор, словарь строится по обучающему корпусу."""
    def __init__(self, chars):
        self.chars = sorted(set(chars))
        self.stoi = {ch: i for i, ch in enumerate(self.chars)}
        self.itos = {i: ch for i, ch in enumerate(self.chars)}

    @classmethod
    def from_text(cls, text):
        return cls(text)

    @property
    def vocab_size(self):
        return len(self.chars)

    def encode(self, text, stop=None):
        check(stop)
        unknown = [c for c in text if c not in self.stoi]
        if unknown:
            text = "".join(c for c in text if c in self.stoi)
        out=[]
        for i,c in enumerate(text):
            if i%16384==0: check(stop)
            out.append(self.stoi[c])
        return out

    def decode(self, ids):
        return "".join(self.itos[int(i)] for i in ids if int(i) in self.itos)

    def save(self, path):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.chars, f, ensure_ascii=False)

    @classmethod
    def load(cls, path):
        with open(path, "r", encoding="utf-8") as f:
            return cls(json.load(f))

class ByteBPE:
    """Byte-level BPE with stable vocabulary and lossless UTF-8 input."""
    def __init__(self, merges=()):
        self.merges=[tuple(x) for x in merges]
        self.tokens=[bytes([i]) for i in range(256)]
        for a,b in self.merges: self.tokens.append(self.tokens[a]+self.tokens[b])
        self.chars={'type':'byte_bpe','merges':[list(x) for x in self.merges]}
    @property
    def vocab_size(self): return len(self.tokens)
    @staticmethod
    def merge(ids,pair,new,stop=None):
        out=[]; i=0
        next_check=0
        while i<len(ids):
            if i>=next_check: check(stop); next_check=i+16384
            if i+1<len(ids) and (ids[i],ids[i+1])==pair: out.append(new); i+=2
            else: out.append(ids[i]); i+=1
        return out
    @classmethod
    def from_text(cls,text,size=384,stop=None):
        from collections import Counter
        ids=list(text[:100000].encode('utf-8')); merges=[]
        for n in range(256,size):
            check(stop)
            counts=Counter(zip(ids,ids[1:]))
            if not counts: break
            pair,count=counts.most_common(1)[0]
            if count<2: break
            merges.append(pair); ids=cls.merge(ids,pair,n,stop)
        return cls(merges)
    def encode(self,text,stop=None):
        check(stop)
        from .fast_bpe import encode
        raw=text.encode('utf-8')
        fast=encode(raw,self.merges,stop)
        if fast is not None: return fast
        ids=list(raw)
        for n,pair in enumerate(self.merges,256): ids=self.merge(ids,pair,n,stop)
        return ids
    def decode(self,ids): return b''.join(self.tokens[int(i)] for i in ids).decode('utf-8',errors='replace')
    def save(self,path):
        with open(path,'w',encoding='utf-8') as f: json.dump(self.chars,f)

def restore(spec):
    return ByteBPE(spec['merges']) if isinstance(spec,dict) else CharTokenizer(spec)
