import os, sys, threading, queue, shutil, subprocess, json, time
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

# Keep writable data outside a PyInstaller one-file extraction directory.
if getattr(sys, "frozen", False):
    APP_HOME = Path(sys.executable).resolve().parent
    if APP_HOME.name.lower() == "runtime":
        APP_HOME = APP_HOME.parent
else:
    APP_HOME = Path(__file__).resolve().parents[1]
APP_HOME.mkdir(parents=True, exist_ok=True)
DATA_DIR = APP_HOME / "data"
CKPT_DIR = APP_HOME / "checkpoints"
DATA_DIR.mkdir(exist_ok=True)
CKPT_DIR.mkdir(exist_ok=True)
CONFIG_PATH = APP_HOME / "config.json"
if not CONFIG_PATH.exists():
    bundled = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1])) / "config.json"
    if bundled.exists():
        shutil.copy2(bundled, CONFIG_PATH)

if getattr(sys, "frozen", False):
    bundled_voice = Path(sys._MEIPASS) / "voice_models"
    if bundled_voice.is_dir():
        for model_dir in bundled_voice.iterdir():
            target = APP_HOME / "voice_models" / model_dir.name
            if model_dir.is_dir() and not target.exists():
                shutil.copytree(model_dir, target)

if getattr(sys, "frozen", False):
    # The model code is bundled into the executable; import it from the frozen package.
    from nexus.model import create_model
    from nexus.tokenizer import CharTokenizer, restore
    import torch
    import nexus.train as trainer
else:
    from nexus.model import create_model
    from nexus.tokenizer import CharTokenizer, restore
    import torch
    import nexus.train as trainer

BG = "#171819"
PANEL = "#202122"
PANEL2 = "#303234"
TEXT = "#eef2f8"
MUTED = "#9aa7ba"
ACCENT = "#a9c5ff"
GREEN = "#49d6a0"
RED = "#ff7185"

class Redirect:
    def __init__(self, q): self.q = q
    def write(self, s):
        if s.strip(): self.q.put(("log", s.rstrip()))
    def flush(self): pass

class NexusStudio:
    def __init__(self, root):
        self.root = root
        self.root.title("JARVIS AI Studio 4.7")
        self.root.geometry("1120x760")
        self.root.minsize(850, 620)
        self.root.configure(bg=BG)
        self.q = queue.Queue()
        self.training = False
        self.chat_busy = False
        self.voice_busy = False
        self.voice_status = tk.StringVar(value="Голос готов")
        self.voice_loop = tk.BooleanVar(value=False)
        self.voice_reply = tk.BooleanVar(value=False)
        self.stop_event = threading.Event()
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.model = None
        self.tokenizer = None
        self.root.report_callback_exception = self.callback_error
        self._style()
        self._build()
        from nexus.extras import attach
        attach(self)
        from nexus.updater import attach_updates
        attach_updates(self, APP_HOME)
        self._populate_navigation()
        self.show_page("Чат")
        self.refresh_files()
        self.refresh_status()
        self.root.after(120, self.poll_queue)

    def callback_error(self, typ, value, tb):
        import traceback
        with (APP_HOME / "errors.log").open("a", encoding="utf-8") as f:
            traceback.print_exception(typ, value, tb, file=f)
        messagebox.showerror("Ошибка действия", str(value), parent=self.root)

    def _style(self):
        style = ttk.Style()
        style.theme_use("clam")
        self.root.option_add("*Background", PANEL)
        self.root.option_add("*Foreground", TEXT)
        self.root.option_add("*Entry.insertBackground", TEXT)
        self.root.option_add("*Text.insertBackground", TEXT)
        style.configure(".", background=PANEL, foreground=TEXT, fieldbackground=PANEL2)
        style.configure("TEntry", fieldbackground=PANEL2, foreground=TEXT)
        style.configure("TButton", background=PANEL2, foreground=TEXT)
        style.configure("TCheckbutton", background=BG, foreground=TEXT)
        style.configure("Horizontal.TProgressbar", background=ACCENT, troughcolor=PANEL2)
        style.map("TButton", background=[("active", "#34476b")])
        style.configure("Treeview", background=PANEL2, foreground=TEXT, fieldbackground=PANEL2,
                        rowheight=29, borderwidth=0, font=("Segoe UI", 9))
        style.configure("Treeview.Heading", background="#303234", foreground=TEXT,
                        font=("Segoe UI", 9, "bold"), relief="flat")
        style.map("Treeview", background=[("selected", "#34476b")])
        style.configure("TCombobox", fieldbackground=PANEL2, background=PANEL2, foreground=TEXT)

    def label(self, parent, text, size=10, color=TEXT, bold=False):
        return tk.Label(parent, text=text, bg=parent.cget("bg"), fg=color,
                        font=("Segoe UI", size, "bold" if bold else "normal"))

    def button(self, parent, text, command, primary=False, width=None):
        b = tk.Button(parent, text=text, command=command, bg=ACCENT if primary else PANEL2,
                      fg="#0b1020" if primary else TEXT, activebackground="#9bb2ff" if primary else "#344158",
                      activeforeground=TEXT if not primary else "#0b1020", relief="flat",
                      bd=0, padx=14, pady=9, cursor="hand2",
                      font=("Segoe UI", 9, "bold"), width=width)
        return b

    def card(self, parent, title, subtitle=None):
        frame = tk.Frame(parent, bg=PANEL, highlightbackground="#303234", highlightthickness=1)
        head = tk.Frame(frame, bg=PANEL); head.pack(fill="x", padx=16, pady=(13, 7))
        self.label(head, title, 11, TEXT, True).pack(anchor="w")
        if subtitle: self.label(head, subtitle, 8, MUTED).pack(anchor="w", pady=(3,0))
        body = tk.Frame(frame, bg=PANEL); body.pack(fill="both", expand=True, padx=16, pady=(5,15))
        return frame, body

    def _build(self):
        shell = tk.Frame(self.root, bg=BG); shell.pack(fill="both", expand=True)
        self.sidebar = tk.Frame(shell, bg=PANEL, width=190); self.sidebar.pack(side="left", fill="y"); self.sidebar.pack_propagate(False)
        self.label(self.sidebar, "JARVIS AI", 19, TEXT, True).pack(anchor="w", padx=18, pady=(22,4))
        self.label(self.sidebar, "LOCAL STUDIO  /  4.7", 9, MUTED).pack(anchor="w", padx=18, pady=(0,20))
        main = tk.Frame(shell, bg=BG); main.pack(side="left", fill="both", expand=True)
        top = tk.Frame(main, bg=BG); top.pack(fill="x", padx=14, pady=10)
        self.button(top, "☰", self.toggle_sidebar).pack(side="left")
        self.page_title = self.label(top, "Чат", 16, TEXT, True); self.page_title.pack(side="left", padx=12)
        self.status_badge = self.label(top, "● ГОТОВ", 9, GREEN, True); self.status_badge.pack(side="right")
        self.workspace = tk.Frame(main, bg=BG); self.workspace.pack(fill="both", expand=True, padx=14, pady=(0,12))
        self.pages = {}; self.nav = {}
        for name in ("Чат", "История", "Обучение", "Самообучение", "База знаний", "Голос", "Мониторинг", "Настройки", "Помощь"):
            self.pages[name] = tk.Frame(self.workspace, bg=BG)
            btn = self.button(self.sidebar, name, lambda n=name: self.show_page(n)); btn.configure(anchor="w"); btn.pack(fill="x", padx=10, pady=3); self.nav[name]=btn
        self.label(self.sidebar, "Локальная нейросеть", 9, MUTED).pack(side="bottom", pady=18)
        body = self.pages["Обучение"]
        split = tk.PanedWindow(body, orient="horizontal", bg=BG, sashwidth=7, bd=0); split.pack(fill="both", expand=True)
        left = tk.Frame(split, bg=BG); right = tk.Frame(split, bg=BG)
        split.add(left, minsize=290, width=340); split.add(right, minsize=150)
        # Dataset panel
        f, b = self.card(left, "01  ОБУЧАЮЩИЕ ДАННЫЕ", "Добавляйте собственные TXT/MD-файлы в корпус модели")
        f.pack(fill="both", expand=True)
        actions = tk.Frame(b, bg=PANEL); actions.pack(fill="x", pady=(0,8))
        self.button(actions, "+ Добавить файлы", self.add_files, True).pack(side="left")
        self.button(actions, "Открыть папку", self.open_data).pack(side="right")
        self.files_tree = ttk.Treeview(b, columns=("size",), show="tree headings", height=10)
        self.files_tree.heading("#0", text="Файл корпуса"); self.files_tree.heading("size", text="Размер")
        self.files_tree.column("#0", width=205); self.files_tree.column("size", width=70, anchor="e")
        self.files_tree.pack(fill="both", expand=True)
        self.button(b, "Удалить выбранный файл", self.remove_file).pack(anchor="w", pady=(9,0))
        self.data_info = self.label(b, "Корпус: —", 8, MUTED); self.data_info.pack(anchor="w", pady=(8,0))

        # Training panel
        f2, b2 = self.card(left, "02  ПАРАМЕТРЫ ОБУЧЕНИЯ", "Безопасные стартовые настройки для компьютера с 8 ГБ ОЗУ")
        f2.pack(fill="x", pady=(14,0))
        self.vars = {}
        cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8")) if CONFIG_PATH.exists() else {}
        fields = [("Итерации", "max_iters", "1500"), ("Batch size", "batch_size", "8"), ("Размер контекста", "block_size", "96")]
        for row, (title, key, default) in enumerate(fields):
            line = tk.Frame(b2, bg=PANEL); line.pack(fill="x", pady=4)
            self.label(line, title, 9, MUTED).pack(side="left")
            var = tk.StringVar(value=str(cfg.get(key, default))); self.vars[key] = var
            ent = tk.Entry(line, textvariable=var, width=9, bg=PANEL2, fg=TEXT, insertbackground=TEXT,
                           relief="flat", justify="center", font=("Segoe UI", 9))
            ent.pack(side="right", ipady=5)

        trainrow = tk.Frame(b2, bg=PANEL); trainrow.pack(fill="x", pady=(12,0))
        self.train_button = self.button(trainrow, "▶  НАЧАТЬ ОБУЧЕНИЕ", self.start_training, True)
        self.train_button.pack(side="left", fill="x", expand=True)
        self.stop_button = self.button(trainrow, "Стоп", self.stop_training)
        self.stop_button.pack(side="left", padx=(7,0))
        self.progress = ttk.Progressbar(b2, mode="indeterminate")
        self.progress.pack(fill="x", pady=(12,4))
        self.progress_text = self.label(b2, "Ожидание запуска", 8, MUTED); self.progress_text.pack(anchor="w")

        train_tab = right
        chat_tab = self.pages["Чат"]
        self.label(train_tab, "ЖУРНАЛ ПРОЦЕССА", 10, TEXT, True).pack(anchor="w", padx=16, pady=(16,8))
        self.log = tk.Text(train_tab, bg="#202122", fg="#cbd5e1", insertbackground=TEXT,
                           relief="flat", wrap="word", font=("Consolas", 9), padx=12, pady=12)
        self.log.pack(fill="both", expand=True, padx=16, pady=(0,16))
        self.log.insert("end", "JARVIS AI Studio готов.\nДобавьте TXT/MD-файлы и нажмите «Начать обучение».\n")
        self.log.configure(state="disabled")
        self.loss_points=[]
        self.loss_canvas=tk.Canvas(train_tab,height=100,bg=PANEL,highlightthickness=0)
        self.loss_canvas.pack(fill="x",padx=16,pady=(0,8))
        self.loss_canvas.bind("<Configure>",lambda e:self.draw_loss())

        self.label(chat_tab, "Чем могу помочь?", 20, TEXT, True).pack(anchor="w", padx=16, pady=(16,8))
        self.chatlog = tk.Text(chat_tab, bg="#202122", fg=TEXT, insertbackground=TEXT,
                               relief="flat", wrap="word", font=("Segoe UI", 10), padx=12, pady=12)
        chat_scroll = tk.Scrollbar(chat_tab, command=self.chatlog.yview)
        # Text and scrollbar share a dedicated expanding container via grid-free packing.
        chat_scroll.pack(side="right", fill="y")
        self.chatlog.configure(yscrollcommand=chat_scroll.set, bg=BG, font=("Segoe UI", 12), spacing1=5, spacing3=9)
        self.chatlog.pack(fill="both", expand=True, padx=16, pady=(0,10))
        self.chatlog.tag_configure("user", foreground=ACCENT, font=("Segoe UI",12,"bold"))
        self.chatlog.insert("end", "NEXUS  ·  Локальный помощник\n\nЗадайте вопрос или воспользуйтесь голосовым вводом.\n")
        entryrow = tk.Frame(chat_tab, bg=PANEL); entryrow.pack(fill="x", padx=16, pady=(0,16))
        self.chat_entry = tk.Entry(entryrow, bg=PANEL2, fg=TEXT, insertbackground=TEXT,
                                   relief="flat", font=("Segoe UI", 10))
        self.chat_entry.pack(side="left", fill="x", expand=True, ipady=10, padx=(0,8))
        self.chat_entry.bind("<Return>", lambda e: self.send_chat())
        self.send_button = self.button(entryrow, "Отправить", self.send_chat, True)
        self.send_button.pack(side="right")

        voicebar = tk.Frame(chat_tab, bg=BG); voicebar.pack(fill="x", padx=16, pady=(0,8))
        from .voice import start as voice_start, stop as voice_stop, settings as voice_settings
        self.button(voicebar, "Говорить", lambda: voice_start(self)).pack(side="left")
        self.button(voicebar, "Стоп", lambda: voice_stop(self)).pack(side="left", padx=4)
        ttk.Checkbutton(voicebar, text="Диалог", variable=self.voice_loop).pack(side="left")
        ttk.Checkbutton(voicebar, text="Озвучивать", variable=self.voice_reply).pack(side="left", padx=4)
        tk.Label(chat_tab, textvariable=self.voice_status, bg=BG, fg=MUTED, wraplength=480, justify="left").pack(anchor="w", padx=16)

    def toggle_sidebar(self):
        if self.sidebar.winfo_manager(): self.sidebar.pack_forget()
        else: self.sidebar.pack(side="left", fill="y", before=self.workspace.master)

    def show_page(self, name):
        for key, page in self.pages.items():
            page.pack_forget()
            self.nav[key].configure(bg=ACCENT if key==name else PANEL, fg="#10131b" if key==name else TEXT)
        self.pages[name].pack(fill="both", expand=True)
        self.page_title.configure(text=name)
        if name=="История" and hasattr(self,"history_text"): self.refresh_history()
        if name=="Чат": self.chat_entry.focus_set()

    def refresh_history(self):
        t=self.history_text; t.configure(state="normal"); t.delete("1.0","end")
        for q,a in self.store.history(100): t.insert("end",f"Вы: {q}\nNEXUS: {a}\n\n")
        t.configure(state="disabled")

    def _populate_navigation(self):
        from .workspace import populate
        populate(self)

    def log_line(self, text):
        self.log.configure(state="normal"); self.log.insert("end", text + "\n")
        self.log.see("end"); self.log.configure(state="disabled")
        import re
        match = re.search(r"Итерация (\d+): train loss ([\d.]+), val loss ([\d.]+)", text)
        if match and hasattr(self,"loss_canvas"):
            self.loss_points.append((int(match[1]),float(match[2]),float(match[3])))
            self.draw_loss()

    def draw_loss(self):
        c=self.loss_canvas; c.delete("all"); w=max(c.winfo_width(),100); h=max(c.winfo_height(),90)
        pts=self.loss_points[-100:]
        if not pts: return
        high=max(max(p[1:]) for p in pts); low=min(min(p[1:]) for p in pts)
        c.create_text(8,8,anchor="nw",text=f"Loss: train {pts[-1][1]:.3f} | val {pts[-1][2]:.3f}",fill=TEXT)
        for k,color in [(1,ACCENT),(2,GREEN)]:
            xy=[(10+i*(w-20)/max(1,len(pts)-1),h-10-(p[k]-low)/max(.001,high-low)*(h-35)) for i,p in enumerate(pts)]
            if len(xy)>1: c.create_line(*[v for pair in xy for v in pair],fill=color,width=2)
            else: x,y=xy[0]; c.create_oval(x-2,y-2,x+2,y+2,fill=color)

    def refresh_files(self):
        for item in self.files_tree.get_children(): self.files_tree.delete(item)
        total = 0; count = 0
        for p in sorted(list(DATA_DIR.glob("*.txt")) + list(DATA_DIR.glob("*.md"))):
            size = p.stat().st_size; total += size; count += 1
            self.files_tree.insert("", "end", iid=str(p), text=p.name, values=(f"{size/1024:.1f} KB",))
        self.data_info.configure(text=f"Файлов: {count}  •  Объём: {total/1024:.1f} KB")

    def add_files(self):
        if self.training: return messagebox.showinfo("Обучение", "Сначала остановите обучение.")
        paths = filedialog.askopenfilenames(title="Добавить обучающие тексты",
                    filetypes=[("Текстовые файлы", "*.txt *.md"), ("Все файлы", "*.*")])
        added = 0
        for name in paths:
            src = Path(name)
            if src.suffix.lower() not in (".txt", ".md"):
                continue
            try:
                from .import_files import import_text
                import_text(src, DATA_DIR); added += 1
            except PermissionError as e:
                messagebox.showerror("Нет доступа", f"{src}\n{e}\nЗакройте файл в других программах или скопируйте его в доступную папку. Остальные файлы будут обработаны.")
            except OSError as e:
                messagebox.showerror("Ошибка копирования", f"{src}: {e}")
        self.refresh_files()
        if added: self.log_line(f"Добавлено файлов: {added}")

    def remove_file(self):
        if self.training: return messagebox.showinfo("Обучение", "Сначала остановите обучение.")
        selected = self.files_tree.selection()
        if not selected: return messagebox.showinfo("Файлы", "Выберите файл корпуса.")
        if not messagebox.askyesno("Удаление", "Удалить выбранные файлы корпуса?"): return
        for item in selected:
            p = Path(item)
            if p.exists(): p.unlink()
        self.refresh_files()

    def open_data(self):
        self.open_folder(DATA_DIR)

    def open_folder(self, path):
        if os.name == "nt": os.startfile(str(path))
        else: subprocess.Popen(["xdg-open", str(path)])

    def start_training(self, automatic=False):
        if self.training or self.chat_busy or self.voice_busy or getattr(self,"collecting",False):
            if not automatic: messagebox.showinfo("Обучение", "Завершите текущую операцию.")
            return False
        try:
            cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            for key in ("max_iters", "batch_size", "block_size"):
                cfg[key] = int(self.vars[key].get())
                if cfg[key] <= 0: raise ValueError(f"{key} должен быть больше нуля")
            if cfg["batch_size"] > 16 or cfg["block_size"] > 128:
                if automatic:
                    self.log_line("Автообучение: большие параметры требуют ручного запуска")
                    self.auto_enabled.set(False)
                    return False
                if not messagebox.askyesno("Большая нагрузка", "Эти параметры могут перегрузить ПК с 8 ГБ ОЗУ. Продолжить?"):
                    return
            CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception as e:
            messagebox.showerror("Параметры неверны", str(e)); return
        selected = None if automatic else ([Path(x) for x in self.files_tree.selection()] or None)
        if not any(DATA_DIR.glob("*.txt")) and not any(DATA_DIR.glob("*.md")):
            if not automatic: messagebox.showinfo("Обучение", "Добавьте материалы или запустите самообучение.")
            return False
        self.model = None
        self.stop_event.clear()
        self.training = True
        self.auto_running = automatic
        self.status_badge.configure(text="● ОБУЧЕНИЕ", bg="#49351d", fg="#ffc66d")
        self.progress.start(12); self.progress_text.configure(text="Модель обучается…")
        self.log_line("=== Запуск обучения ===")
        def worker():
            old = sys.stdout
            try:
                os.environ["NEXUS_HOME"] = str(APP_HOME)
                trainer.ROOT = APP_HOME
                trainer.DATA = DATA_DIR
                trainer.CKPT = CKPT_DIR
                sys.stdout = Redirect(self.q)
                opts=getattr(self,"autonomous_cfg",{}) if automatic else {}
                paths=selected
                if automatic and not opts.get("corrections",True): paths=[p for p in list(DATA_DIR.glob("*.txt"))+list(DATA_DIR.glob("*.md")) if p.name!="dialogues.txt"]
                if paths == []: raise ValueError("Нет материалов для обучения")
                trainer.main(self.stop_event, paths, quality_gate=automatic and opts.get("quality",True), backup=opts.get("backup",True))
            except (Exception, SystemExit) as e:
                self.q.put(("log", f"ОШИБКА: {e}"))
                self.q.put(("auto_error", None))
            finally:
                sys.stdout = old
                self.q.put(("done", None))
        threading.Thread(target=worker, daemon=True).start()
        return True

    def close(self):
        if self.training:
            self.stop_training()
            messagebox.showinfo("Сохранение", "Дождитесь завершения сохранения и закройте окно повторно.")
        elif self.chat_busy or self.voice_busy or getattr(self,"collecting",False):
            messagebox.showinfo("Чат", "Дождитесь окончания генерации.")
        else:
            self.root.destroy()

    def stop_training(self):
        if hasattr(self, "auto_enabled"): self.auto_enabled.set(False)
        if self.training:
            self.stop_event.set()
            self.progress_text.configure(text="Остановка и сохранение…")

    def poll_queue(self):
        try:
            while True:
                kind, value = self.q.get_nowait()
                if kind == "log": self.log_line(value)
                elif kind == "voice":
                    self.chat_entry.delete(0, "end"); self.chat_entry.insert(0, value)
                elif kind == "voice_status":
                    self.voice_status.set(value)
                elif kind == "voice_auto":
                    self.voice_busy = False
                    self.voice_status.set("Голос готов" if value else "Речь не распознана")
                    if value:
                        self.chat_entry.delete(0, "end"); self.chat_entry.insert(0, value); self.send_chat()
                elif kind in ("voice_done", "voice_error"):
                    self.voice_busy = False
                    self.voice_status.set("Голос готов" if kind == "voice_done" else "Ошибка голоса: " + value)
                    if kind == "voice_done" and self.voice_loop.get():
                        from .voice import start
                        start(self)
                elif kind == "chat":
                    self.chat_busy = False
                    self.chatlog.insert("end", value + "\n"); self.chatlog.see("end")
                    if self.voice_reply.get():
                        from .voice import reply
                        reply(self, value)
                    elif self.voice_loop.get():
                        from .voice import start
                        start(self)
                elif kind == "auto_error":
                    if hasattr(self, "auto_enabled"): self.auto_enabled.set(False)
                elif kind == "done":
                    self.model = None
                    self.training = False; self.progress.stop()
                    self.status_badge.configure(text="● ГОТОВ", bg="#17372f", fg=GREEN)
                    self.progress_text.configure(text="Обучение завершено или остановлено")
                    self.refresh_status()
        except queue.Empty: pass
        self.refresh_status()
        self.root.after(120, self.poll_queue)

    def refresh_status(self):
        busy = self.training or self.chat_busy or self.voice_busy or getattr(self,"collecting",False)
        self.send_button.configure(state="disabled" if self.training or self.chat_busy or self.voice_busy else "normal")
        self.train_button.configure(state="disabled" if busy else "normal")
        self.stop_button.configure(state="normal" if self.training else "disabled")
        status = "ОБУЧЕНИЕ" if self.training else "ОТВЕТ" if self.chat_busy else "ГОЛОС" if self.voice_busy else "СБОР ЗНАНИЙ" if getattr(self,"collecting",False) else "ГОТОВ"
        self.status_badge.configure(text="● " + status, bg=BG, fg=ACCENT if busy else GREEN)

    def load_model(self):
        if self.model is not None: return True
        ck = CKPT_DIR / "latest.pt"; tp = CKPT_DIR / "tokenizer.json"
        if not ck.exists():
            raise ValueError("Сначала обучите модель.")
        state = torch.load(ck, map_location="cpu", weights_only=True)
        cfg = state["config"]
        self.tokenizer = restore(state["chars"]) if "chars" in state else CharTokenizer.load(tp)
        from nexus.resources import apply
        device = apply(json.loads(CONFIG_PATH.read_text(encoding="utf-8")))
        self.model = create_model(self.tokenizer.vocab_size, cfg).to(device)
        self.model.load_state_dict(state["model"]); self.model.eval()
        return True

    def send_chat(self):
        if self.training or self.chat_busy or self.voice_busy: return
        prompt = self.chat_entry.get().strip()
        if not prompt: return
        self.chat_busy = True
        self.chat_entry.delete(0, "end")
        self.chatlog.insert("end", f"\nВы: {prompt}\n", "user")
        self.chatlog.insert("end", "NEXUS: ")
        self.chatlog.see("end")
        def worker():
            try:
                mode = json.loads(CONFIG_PATH.read_text(encoding="utf-8")).get("web_mode", "offline")
                hits = self.store.search(prompt)
                if mode == "online" or (mode == "auto" and not hits):
                    from nexus.assist import research as web_answer
                    try:
                        answer = web_answer(prompt)
                        self.store.remember(prompt, answer)
                        self.q.put(("chat", answer)); return
                    except Exception as exc:
                        self.q.put(("log", f"Интернет: {exc}"))
                        if mode == "online": raise
                if hits:
                    from nexus.assist import summarize
                    answer = summarize(prompt, hits)
                    self.store.remember(prompt, answer)
                    self.q.put(("chat", answer)); return
                cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
                if cfg.get("ollama_model"):
                    from nexus.nextgen import local_chat
                    answer = local_chat(cfg["ollama_model"], prompt)
                    self.store.remember(prompt, answer)
                    self.q.put(("chat", answer)); return
                if not self.load_model():
                    self.q.put(("chat", "Модель пока не обучена. Добавьте материалы или включите интернет-поиск.")); return
                ids = self.tokenizer.encode("Пользователь: " + prompt + "\nАссистент: ")
                if not ids: raise ValueError("В запросе нет символов из словаря модели.")
                cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
                with torch.no_grad():
                    out = self.model.generate(torch.tensor([ids], device=next(self.model.parameters()).device), int(cfg.get("generate_tokens", 160)))
                answer = self.tokenizer.decode(out[0].tolist()[len(ids):]).split("Пользователь:")[0]
                self.store.remember(prompt, answer)
                self.q.put(("chat", answer or "(модель не сгенерировала продолжение)"))
            except Exception as e:
                self.q.put(("chat", f"Ошибка: {e}"))
        threading.Thread(target=worker, daemon=True).start()

if __name__ == "__main__":
    root = tk.Tk()
    app = NexusStudio(root)
    root.mainloop()
