import tkinter as tk
from tkinter import ttk

HELP = '''НАЧАЛО РАБОТЫ
Откройте Чат и введите вопрос. Собственная модель изначально не обучена. Для ответов можно использовать базу знаний, интернет или установленную модель Ollama.

КАК ОБУЧАТЬ
1. Откройте Обучение и добавьте UTF-8 файлы TXT/MD. Лучше использовать проверенные тексты и пары «Пользователь: вопрос / Ассистент: ответ».
2. Начните с небольшого корпуса и стандартных параметров. Batch size влияет на память, итерации — на длительность, размер контекста — на объём текста.
3. Нажмите Начать обучение и следите за журналом. Для остановки нажмите квадрат и дождитесь сохранения.
4. Вернитесь в Чат и проверьте ответы. Исправляйте ошибки через обучающие диалоги. Маленькая модель не гарантирует точность и не равна ChatGPT.
5. В разделе Самообучение задайте темы, сохраните настройки и нажмите Запустить. Сбор выполняется из Википедии; проверка loss не подтверждает истинность фактов. Ночью по умолчанию обучение запрещено. CPU — доля потоков, GPU — память CUDA, ОЗУ — мягкий лимит.

БАЗА ЗНАНИЙ
Импорт PDF, DOCX, XLSX и текстов добавляет извлечённый текст в SQLite, но не изменяет веса. Для обучения добавляйте проверенные материалы в корпус отдельно. Интернет-поиск передаёт запрос внешнему поисковику.

ГОЛОС
В разделе Голос выберите и скачайте Vosk либо импортируйте ZIP. Выберите голос Windows. В чате нажмите Говорить, завершите фразу и выдержите паузу. Диалог включает повторное прослушивание. Стоп прекращает запись.

РЕСУРСЫ
Выберите CPU или CUDA в настройках ресурсов. CUDA требует совместимой сборки PyTorch и драйвера. Ограничение памяти мягкое. При нехватке памяти уменьшите batch size и контекст.

ОБНОВЛЕНИЕ И ДАННЫЕ
В Настройках установленной программы можно вручную выбрать доверенный EXE обновления. Перед этим остановите обучение и сохраните копию папок data, checkpoints, voice_models, базы knowledge.sqlite3 и JSON настроек. При запуске обновление не предлагается. Хранилище установленной версии находится в папке установки.
'''

def populate(app):
    from .gui import BG, PANEL, TEXT, MUTED, APP_HOME
    from .voice import settings
    def scroll_text(page, content=''):
        f=tk.Frame(page,bg=BG); f.pack(fill='both',expand=True)
        t=tk.Text(f,bg=PANEL,fg=TEXT,wrap='word',font=('Segoe UI',11),relief='flat',padx=20,pady=16,spacing3=5)
        bar=ttk.Scrollbar(f,command=t.yview); bar.pack(side='right',fill='y'); t.pack(fill='both',expand=True); t.configure(yscrollcommand=bar.set); t.insert('end',content); t.configure(state='disabled'); return t
    def actions(page, labels):
        canvas=tk.Canvas(page,bg=BG,highlightthickness=0); bar=ttk.Scrollbar(page,command=canvas.yview); bar.pack(side='right',fill='y'); canvas.pack(fill='both',expand=True); canvas.configure(yscrollcommand=bar.set)
        frame=tk.Frame(canvas,bg=BG); win=canvas.create_window(0,0,anchor='nw',window=frame)
        frame.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all'))); canvas.bind('<Configure>',lambda e:canvas.itemconfigure(win,width=e.width))
        for label, fn in labels: app.button(frame,label,fn).pack(fill='x',pady=4,padx=10)
    menu=app.tools_menu
    entries={menu.entrycget(i,'label'):i for i in range(menu.index('end')+1) if menu.type(i) in ('command','checkbutton')}
    def commands(names): return [(n,lambda i=entries[n]:menu.invoke(i)) for n in names if n in entries]
    h=app.pages['История']; app.button(h,'Обновить историю',app.refresh_history).pack(anchor='e',pady=6); app.history_text=scroll_text(h)
    app.button(app.pages['Обучение'],'Добавить обучающий диалог',lambda:menu.invoke(entries['Добавить обучающий диалог'])).pack(anchor='w',pady=4)
    app.button(app.pages['Обучение'],'Создать датасет',lambda:menu.invoke(entries['Создать датасет'])).pack(anchor='w',pady=4)
    actions(app.pages['База знаний'],commands(['Импорт документов','Импорт веб-страницы','Одобрить веб-источник для обучения','Сбор знаний по теме','Сопоставить источники','Распознать текст изображения (OCR)']))
    actions(app.pages['Голос'],[('Настройки и скачивание голосовых моделей',lambda:settings(app))])
    actions(app.pages['Мониторинг'],commands(['Мониторинг нагрузки','Ресурсы компьютера','Управление ресурсами']))
    opts=commands(['Управление ресурсами','Режим интернет-поиска','Локальная модель Ollama','Открыть хранилище','Настроить интервал и расписание','Автообучение включено','Проверить синтаксис Python'])
    if hasattr(app,'update_from_exe'): opts.append(('Установить обновление из EXE',app.update_from_exe))
    actions(app.pages['Настройки'],opts)
    scroll_text(app.pages['Помощь'],HELP)
    app.button(app.pages['Чат'],'Исправить ответ',lambda:menu.invoke(entries['Исправить ответ и обучать на примере'])).pack(anchor='w',padx=16,pady=4)
    app.button(app.pages['Чат'],'Калькулятор',lambda:menu.invoke(entries['Калькулятор'])).pack(anchor='w',padx=16,pady=4)
