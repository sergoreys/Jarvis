"""Streaming dialogue import with bounded batches and syntax repair."""
import json, re, hashlib
from pathlib import Path
from .cancellation import check

def repair(raw):
    # Match strings first, so punctuation inside answers is untouched.
    return re.sub(r'"(?:\\.|[^"\\])*"|,\s*(?=[}\]])',lambda m:m.group() if m.group().startswith('"') else '',raw)

def rows_file(path):
    with Path(path).open(encoding='utf-8-sig') as f:
        if Path(path).suffix.lower()=='.jsonl':
            for line in f:
                if line.strip(): yield json.loads(repair(line))
            return
        # Stream individual objects, including nested strings and escapes.
        started=False; ended=False; depth=0; quoted=False; escaped=False; buf=[]; expect=True
        for chunk in iter(lambda:f.read(65536),''):
            for c in chunk:
                if ended:
                    if not c.isspace(): raise ValueError('Текст после JSON-массива')
                elif not started:
                    if c.isspace(): continue
                    if c!='[': raise ValueError('Ожидается JSON-массив')
                    started=True
                elif depth:
                    buf.append(c)
                    if quoted:
                        if escaped: escaped=False
                        elif c=='\\': escaped=True
                        elif c=='"': quoted=False
                    elif c=='"': quoted=True
                    elif c=='{': depth+=1
                    elif c=='}':
                        depth-=1
                        if not depth:
                            yield json.loads(repair(''.join(buf))); buf=[]; expect=False
                elif c.isspace(): continue
                elif c==']': ended=True
                elif c==',' and not expect: expect=True
                elif c=='{' and expect: depth=1; buf=[c]
                else: raise ValueError('Неверный разделитель JSON')
        if not ended: raise ValueError('Незавершённый JSON-массив')

def import_files(root, files, stop=None, folder_name="json_dialogues"):
    from .teacher_engine import parse, normalize
    from .sft import pairs
    seen={normalize(q) for q,a in pairs(root,stop)}; folder=Path(root)/folder_name; folder.mkdir(parents=True,exist_ok=True)
    added=duplicates=invalid=0; batch=[]
    def flush():
        if not batch:return
        body='\n\n'.join(f'Пользователь: {q}\nАссистент: {a}' for q,a in batch)+'\n'
        target=folder/('dialogues_'+hashlib.sha256(body.encode()).hexdigest()+'.txt')
        tmp=target.with_suffix('.tmp'); tmp.write_text(body,encoding='utf-8'); tmp.replace(target); batch.clear()
    try:
        for path in files:
            for row in rows_file(path):
                check(stop)
                try: q,a=parse(json.dumps([row],ensure_ascii=False))[0]
                except (ValueError,TypeError): invalid+=1; continue
                key=normalize(q)
                if key in seen: duplicates+=1; continue
                seen.add(key); batch.append((q,a)); added+=1
                if len(batch)>=500: flush()
    finally: flush()
    return f'Добавлено: {added}; дубликатов: {duplicates}; некорректных: {invalid}. Веса не изменены; запустите SFT.'
