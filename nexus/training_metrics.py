"""Loss measurements only, with bounded recent history for charts."""
import json, math
from collections import deque
from pathlib import Path

class Metrics:
    def __init__(self):
        self.steps=deque(maxlen=240)
        self.evals=deque(maxlen=120)
        self.run=None
    def reset(self,run=None):
        self.steps.clear(); self.evals.clear(); self.run=run
    def add(self,event):
        kind=event.get('kind')
        if kind=='plan':
            self.reset(event.get('run'));return
        try:
            n=int(event['iteration'])
            if kind=='step':
                v=float(event['loss'])
                if math.isfinite(v):self.steps.append((n,v))
            elif kind=='eval':
                a,b=float(event['train']),float(event['val'])
                if math.isfinite(a) and math.isfinite(b):self.evals.append((n,a,b))
        except (KeyError,ValueError,TypeError,OverflowError):pass
    def load(self,path):
        self.reset()
        try:
            with Path(path).open('rb') as f:
                f.seek(0,2); size=f.tell(); f.seek(max(0,size-262144))
                if size>262144:f.readline()
                lines=f.read().splitlines()
        except OSError:return
        for line in lines:
            try: row=json.loads(line)
            except (ValueError,UnicodeError):continue
            if not isinstance(row,dict):continue
            run=row.get('run')
            if run!=self.run:self.reset(run)
            if 'batch' in row:self.add(dict(kind='step',iteration=row.get('iteration'),loss=row['batch']))
            else:self.add(dict(kind='eval',iteration=row.get('iteration'),train=row.get('train'),val=row.get('val')))
    def series(self):
        # Historic snapshots have only evaluation data, not per-step loss.
        if self.steps:
            train=list(self.steps)
            first=train[0][0]
            val=[(n,b) for n,a,b in self.evals if n>=first-1]
        else:
            train=[(n,a) for n,a,b in self.evals]
            val=[(n,b) for n,a,b in self.evals]
        return train,val
