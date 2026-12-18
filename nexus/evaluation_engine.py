"""Deterministic, small answer benchmark; no network or retrieval."""
import json, re, time, math, shutil, os, unicodedata
from pathlib import Path
from .cancellation import check
CASES = (
 ('Математика','Сколько будет 17 + 26?','43'),
 ('Математика','Сколько будет 9 умножить на 7?','63'),
 ('Математика','Сколько будет 84 разделить на 4?','21'),
 ('Русский язык','Как правильно: жираф или жыраф?','жираф'),
 ('Русский язык','Как правильно: чюдо или чудо?','чудо'),
 ('Русский язык','Антоним слова высокий?','низкий'),
 ('Логика','Все кошки — животные. Мурка — кошка. Мурка животное? Ответь да или нет.','да'),
 ('Логика','Что больше: 19 или 12?','19'),
 ('Диалог','Ответь одним словом: привет','привет'),
 ('Диалог','Напиши только слово спасибо','спасибо'),
)
def normalize(s):
    s=unicodedata.normalize('NFKC',s).casefold().replace('ё','е')
    s=''.join(c for c in s if unicodedata.category(c) not in ('Cf','Cc') or c.isspace())
    return re.sub(r'[^\w]+',' ',s).strip()
def grade(answer,expected):
    # Preserve signs and decimal separators for numeric answers.
    if re.fullmatch(r'[+-]?\d+(?:[.,]\d+)?', expected.strip()):
        from decimal import Decimal
        raw=unicodedata.normalize('NFKC',answer).casefold().strip().replace('−','-')
        match=re.fullmatch(r'(?:(?:правильный ответ|ответ)\s*[:—]?\s*)?([+-]?\d+(?:[.,]\d+)?)[.!]?',raw)
        ok=bool(match and Decimal(match[1].replace(',','.'))==Decimal(expected.replace(',','.')))
        return ok,'Числовое совпадение' if ok else 'Числовой ответ не совпадает'
    a,e=normalize(answer),normalize(expected)
    if a==e: return True,'Совпадение после нормализации'
    # Only explicit answer wrappers; never accept arbitrary substring matches.
    for prefix in ('ответ ','правильный ответ ','антоним ','антоним слова высокий ','противоположное слово ','правильное написание '):
        if a==prefix+e: return True,'Допустимая форма ответа'
    return False,'Пустой ответ' if not a else 'Ответ не совпадает с эталоном или допустимой формой'

# Extended benchmark is separate from the inexpensive training gate.
EXTENDED_CASES=CASES+tuple(('Математика',f'Сколько будет {i} + {i+7}?',str(2*i+7)) for i in range(31,61))+tuple(('Математика',f'Сколько будет {i} умножить на 3?',str(i*3)) for i in range(31,61))+tuple(('Логика',f'Что больше: {i} или {i-1}?',str(i)) for i in range(71,101))
def evaluate(model,tok,stop=None,cases=CASES,max_tokens=24,progress=None):
    import torch
    from .sft import PROMPT,ANSWER,END
    device=next(model.parameters()).device; was=model.training; model.eval(); rows=[]
    try:
        with torch.no_grad():
            for category,q,expected in cases:
                check(stop); ids=tok.encode(PROMPT+q+ANSWER,stop); out=[]
                if ids:
                    for _ in range(max_tokens):
                        check(stop); x=torch.tensor([(ids+out)[-model.block_size:]],device=device)
                        logits,_=model(x); out.append(int(logits[0,-1].argmax()))
                        if END in tok.decode(out): break
                answer=tok.decode(out).split(END)[0].strip(); passed,reason=grade(answer,expected)
                rows.append(dict(category=category,question=q,expected=expected,answer=answer,passed=passed,reason=reason))
                if progress:progress(len(rows),len(cases))
    finally: model.train(was)
    return dict(correct=sum(r['passed'] for r in rows),total=len(rows),rows=rows)
def permits(before,after):
    a,b=before['rows'],after['rows']
    if not a or len(a)!=len(b): return False
    if any((x.get('question'),x.get('expected'),x.get('category'))!=(y.get('question'),y.get('expected'),y.get('category')) for x,y in zip(a,b)): return False
    if any(r['correct']!=sum(bool(x['passed']) for x in r['rows']) or r.get('total',len(r['rows']))!=len(r['rows']) for r in (before,after)): return False
    return after['correct']>=before['correct'] and all(not x['passed'] or y['passed'] for x,y in zip(a,b))
def record(folder,before,after=None,accepted=None):
    folder=Path(folder); folder.mkdir(parents=True,exist_ok=True)
    with (folder/'evaluation.jsonl').open('a',encoding='utf-8') as f:
        f.write(json.dumps(dict(timestamp=time.time(),before=before,after=after,accepted=accepted),ensure_ascii=False)+'\n')
def backup_checkpoint(folder):
    folder=Path(folder); source=folder/'latest.pt'
    if not source.exists(): raise ValueError('Нет сохранённой модели')
    dest=folder/'backups'/('evaluation_'+str(time.time_ns())+'.pt'); dest.parent.mkdir(exist_ok=True)
    tmp=dest.with_suffix('.tmp'); shutil.copy2(source,tmp); os.replace(tmp,dest); return dest
def inspect(folder,config,stop=None,extended=False):
    import torch
    from .model import create_model
    from .tokenizer import restore
    from .resources import apply,check_ram
    folder=Path(folder); check_ram(config); device=apply(config)
    state=torch.load(folder/'latest.pt',map_location='cpu',weights_only=True); tok=restore(state['chars']); model=create_model(tok.vocab_size,state['config']); model.load_state_dict(state['model']); del state; model.to(device)
    result=evaluate(model,tok,stop,EXTENDED_CASES if extended else CASES)
    if extended:
        with (folder/'evaluation_extended.jsonl').open('a',encoding='utf-8') as f: f.write(json.dumps(dict(timestamp=time.time(),result=result),ensure_ascii=False)+'\n')
    else: record(folder,result)
    return format_result(result)
def format_result(result):
    return f"Результат: {result['correct']}/{result['total']}\n\n"+'\n\n'.join(f"{r['category']} | {'OK' if r['passed'] else 'Не зачтено'}\n{r['question']}\nОтвет: {r['answer']}\nОжидалось: {r['expected']}\nПричина: {r.get('reason','не записана')}" for r in result['rows'])
