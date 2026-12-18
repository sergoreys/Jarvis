import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog
import threading, os
from pathlib import Path
from .knowledge import Store, read_document, fetch_page

def attach(app):
    from .gui import APP_HOME, DATA_DIR
    app.store=Store(APP_HOME/'knowledge.sqlite3')
    menu=tk.Menu(app.root); app.root.config(menu=menu)
    tools=tk.Menu(menu,tearoff=False); menu.add_cascade(label='Инструменты',menu=tools)
    def task(fn):
        def run():
            try: app.q.put(('log',fn()))
            except Exception as e: app.q.put(('log',f'Ошибка: {e}'))
        threading.Thread(target=run,daemon=True).start()
    def documents():
        paths=filedialog.askopenfilenames(filetypes=[('Документы','*.txt *.md *.pdf *.docx *.xlsx')])
        def work():
            for p in paths: app.store.add(p,read_document(p))
            return f'Импортировано: {len(paths)}'
        if paths: task(work)
    def web():
        url=simpledialog.askstring('Интернет','Введите URL страницы')
        if url: task(lambda: (app.store.add(url,fetch_page(url)), 'Страница добавлена')[1])
    def history():
        w=tk.Toplevel(app.root); w.title('История диалогов'); t=tk.Text(w,wrap='word'); t.pack(fill='both',expand=True)
        for q,a in app.store.history(100): t.insert('end',f'Вы: {q}\nNEXUS: {a}\n\n')
        t.config(state='disabled')
    def resources():
        import torch, psutil
        messagebox.showinfo('Ресурсы',f'CPU: {os.cpu_count()} потоков\nRAM: {psutil.virtual_memory().total/2**30:.1f} ГБ\nCUDA: {torch.cuda.is_available()}\nGPU: {torch.cuda.get_device_name(0) if torch.cuda.is_available() else "CPU"}')
    def dialogue():
        q=simpledialog.askstring('Обучающий диалог','Вопрос')
        if not q: return
        a=simpledialog.askstring('Обучающий диалог','Правильный ответ')
        if not a: return
        if app.training: messagebox.showwarning('Обучение','Сначала остановите обучение'); return
        with (DATA_DIR/'dialogues.txt').open('a',encoding='utf-8') as f: f.write(f'\nПользователь: {q}\nАссистент: {a}\n')
        app.refresh_files()
    def speak():
        h=app.store.history(1)
        if not h: return
        def work():
            import pyttsx3
            e=pyttsx3.init(); e.say(h[-1][1]); e.runAndWait(); return 'Озвучивание завершено'
        task(work)
    from .dataset import dialog as dataset_dialog
    from .monitor import dialog as monitor_dialog
    for label,fn in [('Создать датасет',lambda: dataset_dialog(app)),('Мониторинг нагрузки',lambda: monitor_dialog(app)),('Импорт документов',documents),('Импорт веб-страницы',web),('История диалогов',history),('Добавить обучающий диалог',dialogue),('Ресурсы компьютера',resources),('Управление ресурсами',lambda: __import__('nexus.resources',fromlist=['dialog']).dialog(app)),('Озвучить последний ответ',speak)]: tools.add_command(label=label,command=fn)

    app.tools_menu = tools
    from .auto_train import attach_scheduler
    attach_scheduler(app, tools)
    tools.add_command(label="Открыть хранилище", command=lambda: app.open_folder(APP_HOME))

    def web_settings():
        import json
        from .gui import CONFIG_PATH
        if app.training or app.chat_busy: return
        cfg=json.loads(CONFIG_PATH.read_text(encoding='utf-8'))
        mode=simpledialog.askstring('Интернет','offline / auto / online (запрос передается поисковику)',initialvalue=cfg.get('web_mode','offline'))
        if mode in ('offline','auto','online'):
            cfg['web_mode']=mode; CONFIG_PATH.write_text(json.dumps(cfg,ensure_ascii=False,indent=2),encoding='utf-8')
    def approve_web():
        if app.training or app.chat_busy:return
        url=simpledialog.askstring('Проверенный источник','URL проверенной страницы')
        if not url:return
        if not messagebox.askyesno('Подтверждение','Вы проверили источник и разрешаете использовать его текст для обучения?'):return
        def work():
            import hashlib
            body=fetch_page(url)
            app.store.add(url,body)
            target=DATA_DIR/('web_'+hashlib.sha256(url.encode()).hexdigest()[:16]+'.txt')
            tmp=target.with_suffix('.tmp');tmp.write_text(body,encoding='utf-8');tmp.replace(target)
            return 'Источник добавлен в учебную базу; обновите список файлов.'
        task(work)
    tools.add_command(label='Режим интернет-поиска',command=web_settings)
    tools.add_command(label='Одобрить веб-источник для обучения',command=approve_web)

    from .advanced import attach as advanced_attach
    advanced_attach(app,tools,task)
    from .diagnostics import attach as diagnostics_attach
    diagnostics_attach(app,tools)
    from .nextgen import attach as nextgen_attach
    nextgen_attach(app,tools,task)
    from .adaptive import attach as adaptive_attach
    adaptive_attach(app,tools,task)
