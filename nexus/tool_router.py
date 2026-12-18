"""Conservative deterministic routing; only explicit user requests trigger side effects."""
import re
from dataclasses import dataclass

@dataclass(frozen=True)
class Route:
    tool: str
    query: str

FORMATS = {'word':'word','docx':'word','excel':'excel','xlsx':'excel','pdf':'pdf','powerpoint':'powerpoint','pptx':'powerpoint'}
CREATE = re.compile(r'^(?:пожалуйста[, ]+)?(?:создай(?:те)?|подготовь(?:те)?|составь(?:те)?|сделай(?:те)?|сформируй(?:те)?)\s+(.+)$',re.I|re.S)
FORMAT = re.compile(r'\b(word|docx|excel|xlsx|pdf|powerpoint|pptx)\b',re.I)
WEB = re.compile(r'^(?:пожалуйста[, ]+)?(?:найди(?:те)?|поищи(?:те)?|проверь(?:те)?)\s+(.+?)\s+(?:в интернете|в сети)(?:\s*[:—-]?\s*(.*))?$',re.I|re.S)

def route(query):
    q=query.strip()
    from .artifact_workspace import PATTERN
    from .research import requested
    if PATTERN.fullmatch(q): return Route('artifact',q)
    if requested(q): return Route('research',q)
    if '\n' in q or len(q)>4000: return Route('chat',query)
    m=CREATE.fullmatch(q)
    if m:
        task=m.group(1)
        formats={FORMATS[x.lower()] for x in FORMAT.findall(task)}
        if len(formats)==1 and not re.search(r'\b(?:не|без|или|как|пример|шаблон команды)\b',task,re.I):
            fmt=formats.pop()
            return Route('artifact',f'Создай {fmt}: {task}')
    m=WEB.fullmatch(q)
    if m and not re.search(r'\b(?:не|без|или)\b',q,re.I):
        return Route('research','Найди в интернете: '+ ' '.join(x for x in m.groups() if x))
    return Route('chat',query)
