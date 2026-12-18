"""User-approved local installer updates; no unsigned remote auto-execution."""
import sys, subprocess, os
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox
VERSION = '4.9.0'

def attach_updates(app, home):
    if not getattr(sys, 'frozen', False) or os.name != 'nt':
        return
    def update():
        if app.training or app.chat_busy or app.voice_busy or getattr(app,"collecting",False):
            messagebox.showwarning('Обновление', 'Сначала завершите обучение и диалог.'); return
        path = filedialog.askopenfilename(title='Выберите доверенный установщик NEXUS', filetypes=[('Установщик EXE','*.exe')])
        if not path: return
        if not messagebox.askyesno('Обновление', 'Запустить выбранный EXE? Используйте только доверенный установщик NEXUS. Программа закроется. Перед обновлением сохраните резервную копию данных.'):
            return
        if app.training or app.chat_busy or app.voice_busy or getattr(app,"collecting",False):
            messagebox.showwarning('Обновление','Программа занята.'); return
        try:
            if hasattr(app,'auto_enabled'): app.auto_enabled.set(False)
            subprocess.Popen([str(Path(path).resolve()), '/DIR='+str(home)], cwd=str(home))
        except OSError as e:
            messagebox.showerror('Обновление',str(e)); return
        app.root.destroy()
    app.update_from_exe = update
    menu = app.root.nametowidget(app.root.cget('menu'))
    updates = tk.Menu(menu, tearoff=False)
    menu.add_cascade(label='Обновление',menu=updates)
    updates.add_command(label='Установить новую версию из EXE',command=update)
    updates.add_command(label='Версия '+VERSION,command=lambda: messagebox.showinfo('NEXUS',VERSION))
