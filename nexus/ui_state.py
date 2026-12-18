"""Small, testable presentation policies without Qt dependencies."""
from collections import deque
import math

CHAT_MODES={'standard':('JARVIS Native','Собственная нейросеть и локальные инструменты.')}
def chat_mode(value):return 'standard'

def recent_messages(messages,count=60,char_budget=100000):
    """Bound visual rendering, keeping most recent complete messages where possible."""
    reverse=[]; used=0
    for role,content in reversed(messages[-count:]):
        content=str(content); room=char_budget-used
        if room<=0:break
        if len(content)>room:
            content=content[:room]+'\n\n[Текст сокращён только в отображении; используйте копирование полного ответа.]'
        reverse.append((role,content));used+=len(content)
    return list(reversed(reverse))

def action_positions(titles,threshold=29):
    row=col=0
    for title in titles:
        if len(title)>threshold:
            if col:row+=1;col=0
            yield row,0,2;row+=1
        else:
            yield row,col,1;col+=1
            if col==2:row+=1;col=0

class ResourceHistory:
    def __init__(self,capacity=120):self.samples=deque(maxlen=capacity)
    def add(self,cpu,ram,gpu):
        def clean(x):
            if x is None:return None
            try:x=float(x)
            except (TypeError,ValueError):return None
            return min(100,max(0,x)) if math.isfinite(x) else None
        self.samples.append(tuple(clean(x) for x in (cpu,ram,gpu)))
    def series(self):
        return [list(s) for s in zip(*self.samples)] if self.samples else [[],[],[]]
