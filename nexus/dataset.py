import json
from pathlib import Path

def export_dataset(paths, target):
    from .knowledge import read_document
    parts=[]
    for p in paths:
        p=Path(p)
        if p.suffix.lower()=='.jsonl':
            for i,line in enumerate(p.read_text(encoding='utf-8-sig').splitlines(),1):
                if not line.strip(): continue
                obj=json.loads(line)
                q,a=obj['question'],obj['answer']
                if not isinstance(q,str) or not isinstance(a,str) or not q.strip() or not a.strip(): raise ValueError(f'{p.name}:{i}: нужны question и answer')
                parts.append(f'Пользователь: {q}\nАссистент: {a}')
        else: parts.append(read_document(str(p)))
    result='\n\n'.join(parts).strip()
    if not result: raise ValueError('Пустой датасет')
    target=Path(target); tmp=target.with_suffix('.tmp'); tmp.write_text(result,encoding='utf-8'); tmp.replace(target)

def dialog(app):
    from tkinter import filedialog,messagebox,simpledialog
    from .gui import DATA_DIR
    if app.training or app.chat_busy: return
    paths=filedialog.askopenfilenames(filetypes=[('Датасет и документы','*.txt *.md *.jsonl *.pdf *.docx *.xlsx')])
    if not paths: return
    name=simpledialog.askstring('Датасет','Название набора')
    if not name: return
    if not name.strip() or any(c in name for c in '/\\:*?"<>|') or name in ('.','..'): return
    target=DATA_DIR/(name+'.txt')
    if target.exists() and not messagebox.askyesno('Датасет','Заменить существующий набор?'): return
    try: export_dataset(paths,target); app.refresh_files(); messagebox.showinfo('Датасет','Набор создан. Выберите его в списке файлов для обучения.')
    except Exception as e: messagebox.showerror('Датасет',str(e))
