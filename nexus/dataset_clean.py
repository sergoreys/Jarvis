"""Non-destructive text preparation for language-model training."""
import re, unicodedata, hashlib
from dataclasses import dataclass
from .cancellation import check

@dataclass
class Stats:
    files: int = 0
    duplicates: int = 0
    empty: int = 0
    original_chars: int = 0
    clean_chars: int = 0

def clean_text(text):
    text = unicodedata.normalize('NFC', text).replace('\r\n','\n').replace('\r','\n')
    text = ''.join(c for c in text if c in '\n\t' or unicodedata.category(c) not in ('Cc','Cf') and c != '\ufffd')
    text = re.sub(r'(?im)^\s*(?:Источник|Лицензия|Source|License)\s*:[^\n]*', '', text)
    text = re.sub(r'(?i)https?://[^\s<>]+|www\.[^\s<>]+', '', text)
    text = re.sub(r'(?:%[0-9a-fA-F]{2}){2,}', '', text)
    text = re.sub(r'(?im)^\s*(?:cookie policy|политика конфиденциальности|все права защищены|принять все cookies)\s*$', '', text)
    text = '\n'.join(line.rstrip() for line in text.split('\n'))
    return re.sub(r'\n{3,}', '\n\n', text).strip()

def prepare_parts(documents, stop=None):
    stats=Stats(); seen=set(); parts=[]
    for body in documents:
        check(stop); stats.files+=1; stats.original_chars+=len(body)
        cleaned=clean_text(body)
        if not cleaned: stats.empty+=1; continue
        key=hashlib.sha256(' '.join(cleaned.split()).encode()).digest()
        if key in seen: stats.duplicates+=1; continue
        seen.add(key); parts.append(cleaned); stats.clean_chars+=len(cleaned)
    return parts, stats

def prepare(documents, stop=None):
    parts, stats = prepare_parts(documents, stop)
    return '\n\n'.join(parts), stats

def audit(paths):
    from .corpus import read_text
    errors=[]
    def bodies():
        for p in paths:
            try: yield read_text(p)
            except (OSError, UnicodeError): errors.append(str(p))
    _, s=prepare(bodies())
    return (f'Прочитано: {s.files}\nДубликатов: {s.duplicates}\nПустых: {s.empty}\n'
            f'Символов до: {s.original_chars}\nПосле: {s.clean_chars}\nОшибок чтения: {len(errors)}\n'
            + '\n'.join(errors) + '\nОригиналы не изменены.')
