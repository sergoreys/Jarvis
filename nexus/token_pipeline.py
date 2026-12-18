"""Bounded independent text segments; cache keyed by tokenizer and segment content."""
import hashlib, json, time, os, tempfile
from pathlib import Path
import torch
from .cancellation import check

CHUNK = 32768

def signature(tokenizer):
    return json.dumps(tokenizer.chars,sort_keys=True).encode()

def corpus_key(tokenizer,parts):
    h=hashlib.sha256(b'nexus-segment-v1\0'+signature(tokenizer))
    for part in parts:
        h.update(b'\0'); h.update(part.encode())
    return h.hexdigest()

def tokenize(tokenizer,parts,folder,stop=None,guard=lambda:None,report=lambda e:None):
    folder=Path(folder); folder.mkdir(parents=True,exist_ok=True)
    sig=signature(tokenizer); total=sum(map(len,parts))+2*max(0,len(parts)-1)
    done=0; hits=0; count=0; started=time.monotonic(); last=0; blocks=[]
    for index,part in enumerate(parts,1):
        # Explicit boundaries: no BPE merges across chunks or documents.
        for text in (["\n\n"] if index>1 else []):
            blocks.append(torch.tensor(tokenizer.encode(text,stop),dtype=torch.int32)); done+=len(text)
        for offset in range(0,len(part),CHUNK):
            check(stop); guard(); text=part[offset:offset+CHUNK]
            key=hashlib.sha256(b'v1\0'+sig+b'\0'+text.encode()).hexdigest(); path=folder/(key+'.pt'); ids=None
            if path.exists():
                try:
                    candidate=torch.load(path,map_location='cpu',weights_only=True)
                    if isinstance(candidate,torch.Tensor) and candidate.dtype==torch.int32 and candidate.ndim==1 and (not candidate.numel() or (int(candidate.min())>=0 and int(candidate.max())<tokenizer.vocab_size)):
                        ids=candidate; hits+=1
                except Exception: pass
            if ids is None:
                ids=torch.tensor(tokenizer.encode(text,stop),dtype=torch.int32); check(stop); guard()
                fd,tmp=tempfile.mkstemp(dir=folder,suffix='.tmp'); os.close(fd)
                try: torch.save(ids,tmp); os.replace(tmp,path)
                finally: Path(tmp).unlink(missing_ok=True)
            blocks.append(ids); done+=len(text); count+=ids.numel(); now=time.monotonic()
            if now-last>=1 or done==total:
                elapsed=max(.001,now-started); speed=done/elapsed
                report(dict(kind='tokenize',done=done,total=total,file=index,files=len(parts),tokens=count,hits=hits,speed=speed,eta=(total-done)/speed if speed else 0,elapsed=elapsed)); last=now
    check(stop); guard()
    result=torch.cat(blocks) if blocks else torch.empty(0,dtype=torch.int32)
    del blocks
    guard(); return result
