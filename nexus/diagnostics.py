import ast

def check_python(source):
    try:
        tree=ast.parse(source)
        compile(tree,'<user code>','exec')
        return 'Синтаксис Python корректен. Код не выполнялся.'
    except SyntaxError as e:
        return f'Строка {e.lineno}: {e.msg}'

def attach(app,menu):
    from tkinter import filedialog,messagebox
    from pathlib import Path
    def check():
        p=filedialog.askopenfilename(filetypes=[('Python','*.py')])
        if p:
            try: messagebox.showinfo('Проверка кода',check_python(Path(p).read_text(encoding='utf-8-sig')))
            except Exception as e: messagebox.showerror('Ошибка',str(e))
    menu.add_command(label='Проверить синтаксис Python',command=check)
