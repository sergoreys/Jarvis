import tkinter as tk
from tkinter import simpledialog,messagebox,filedialog
from .assist import correction

def attach(app,menu,task):
    from .gui import DATA_DIR
    def fix():
        if app.training or app.chat_busy:return
        h=app.store.history(1)
        q=simpledialog.askstring('Исправление','Вопрос',initialvalue=h[-1][0] if h else '')
        if not q:return
        a=simpledialog.askstring('Исправление','Правильный ответ')
        if not a:return
        p=correction(DATA_DIR,q,a); app.store.add(str(p),a); app.refresh_files()
    def voice():
        from .voice import start
        start(app)
    def image_text():
        path=filedialog.askopenfilename(filetypes=[('Изображения','*.png *.jpg *.jpeg *.bmp')])
        if not path:return
        def work():
            import pytesseract
            from PIL import Image
            body=pytesseract.image_to_string(Image.open(path),lang='rus+eng')
            if not body.strip():return 'Текст не найден'
            app.store.add(path,body); return 'OCR: '+body
        task(work)
    menu.add_command(label='Исправить ответ и обучать на примере',command=fix)
    menu.add_command(label='Голосовой ввод (Vosk)',command=voice)
    menu.add_command(label='Распознать текст изображения (OCR)',command=image_text)
