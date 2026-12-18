"""Exact ranked BPE using a linked list and priority queue."""
import heapq
from .cancellation import check

def encode(raw, merges, stop=None):
    check(stop)
    ids=list(raw); n=len(ids)
    if n<2 or not merges: return ids
    ranks={pair:i for i,pair in enumerate(merges,256)}
    # Noncanonical vocabularies with duplicate pairs use the reference algorithm.
    if len(ranks)!=len(merges): return None
    prev=list(range(-1,n-1)); nxt=list(range(1,n+1)); heap=[]
    def push(i):
        if i>=0 and nxt[i]<n:
            rank=ranks.get((ids[i],ids[nxt[i]]))
            if rank is not None: heapq.heappush(heap,(rank,i))
    for i in range(n-1):
        if i%4096==0: check(stop)
        push(i)
    steps=0
    while heap:
        steps+=1
        if steps%4096==0: check(stop)
        rank,i=heapq.heappop(heap)
        if ids[i]<0 or nxt[i]>=n: continue
        j=nxt[i]
        if ranks.get((ids[i],ids[j]))!=rank: continue
        ids[i]=rank; ids[j]=-1; nxt[i]=nxt[j]
        if nxt[i]<n: prev[nxt[i]]=i
        push(prev[i]); push(i)
    check(stop)
    return [v for v in ids if v>=0]
