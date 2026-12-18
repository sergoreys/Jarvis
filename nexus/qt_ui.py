from .qt_journal import Journal
from .learning_activity import Activity, OPERATIONS, duration, load_last, persist
from .task_queue import DownloadQueue
from .system_health import NvidiaMonitor
from .help_content import GUIDE, help_text
from .corpus import paths as corpus_paths, category, read_text, save_import
"""Qt frontend; legacy frontend remains available for advanced tools."""
import json, sys, threading, queue, shutil, datetime, time, os
from pathlib import Path
from PySide6.QtCore import Qt, QTimer, Signal, QObject, QUrl
from PySide6.QtGui import QDesktopServices, QPainter, QColor, QPen, QShortcut, QKeySequence
import re
from PySide6.QtWidgets import (QApplication,QMainWindow,QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QStackedWidget,QListWidget,QTextBrowser,QPlainTextEdit,QLineEdit,QComboBox,QSpinBox,QCheckBox,QFileDialog,QMessageBox,QFormLayout,QProgressBar,QScrollArea,QDoubleSpinBox,QInputDialog,QSlider,QTabWidget,QDialog,QTreeWidget,QTreeWidgetItem,QMenu,QGroupBox,QGridLayout,QSizePolicy)
from .runtime import APP_HOME, DATA_DIR, CKPT_DIR, CONFIG_PATH, ModelSession, load_config
from .knowledge import Store, read_document
from .voice_models import MODELS, DEFAULT, ready, install
from .auto_train import DEFAULT as AUTO_DEFAULT
from .learning_engine import collect
from .ui_theme import stylesheet, normalize_theme
STYLE=stylesheet("dark") 
from .qt_graph import LossGraph
from .training_metrics import Metrics
from .ui_state import CHAT_MODES,chat_mode,recent_messages,action_positions,ResourceHistory
class Events(QObject):
    result=Signal(str,object)
class Window(QMainWindow):
    def __init__(self):
        super().__init__(); self.setWindowTitle('JARVIS AI Studio 3.1.0-rc'); self.resize(1180,820); self.setMinimumSize(820,600)
        from .ui_performance import TickMetrics
        self.tick_metrics=TickMetrics(); self.nvidia_monitor=NvidiaMonitor(); self.next_hardware_poll=0; self.next_backup_check=0; self.next_storage_cleanup=0; self.storage_dialog_open=False; self.closing=False; self.workers={}; self.downloads=DownloadQueue(path=APP_HOME/'download_queue.json'); self.events=Events(); self.events.result.connect(self.finished); self.store=Store(APP_HOME/'knowledge.sqlite3'); self.busy=set(); self.stop=threading.Event(); self.voice_stop=threading.Event(); self.voice_session=False; self.voice_turn=False; self.voice_interrupted=threading.Event(); self.voice_capture=[]; self.voice_source=None; self.speech_stop=threading.Event(); self.model=None; self.tokenizer=None; self.messages=[]; self.q=queue.Queue(); self.next_auto=0; self.topic_index=0; self.auto_running=False; self.collect_stop=threading.Event(); self.auto_pending=False; self.auto_messages=queue.Queue(); self.auto_teacher_verified=False; self.auto_ready_announced=False; self.activity=Activity(); self.auto_last_path=APP_HOME/'last_learning_result.json'; self.auto_wait_reason='Готов к запуску'; self.auto_tick_error=''; self.auto_force_corpus=False
        os.environ["NEXUS_APPROVED_HOSTS"]=self.cfg().get("approved_hosts","")
        os.environ["NEXUS_BROWSER_VISIBLE"]="1" if self.cfg().get("browser_visible",False) else "0"
        self.metrics=Metrics(); self.metrics.load(APP_HOME/'learning_history.jsonl')
        self.teacher_turn=True; self.alice_turn=True; self.auto_sft_next=False; self.auto_eval_pending=False; self.collected_ready=False; self.train_done=0; self.train_total=0; self.train_clock=0.0
        self.auto_path=APP_HOME/'autonomous.json'; self.auto=AUTO_DEFAULT.copy()
        try: self.auto.update(json.loads(self.auto_path.read_text(encoding='utf-8')))
        except (OSError,ValueError): pass
        self.auto['alice']=False  # require fresh consent each application session
        # Apply the requested defaults once on upgrade, then retain user edits.
        if self.auto.get('defaults_revision',0)<496:
            self.auto.update(web=True,learn=True,quality=True,backup=True,parallel=True,gaps=True,corrections=True,startup=True,night=True,enabled=False,defaults_revision=496)
            self.auto_path.write_text(json.dumps(self.auto,ensure_ascii=False,indent=2),encoding='utf-8')
            self.save_cfg(device='auto',web_mode='auto',adaptive_batch=True,adaptive_lr=True,early_stopping=True,flash_attention=True,adaptive_resources=True)
        if self.cfg().get('settings_revision',0)<497:
            self.save_cfg(settings_revision=497,device='auto',web_mode='auto',adaptive_batch=True,adaptive_lr=True,early_stopping=True,flash_attention=True,adaptive_resources=True,compile_model=False)
        if self.cfg().get('hardware_revision',0)<500:
            from .profiles import profile, architecture
            opts=profile()
            if not (CKPT_DIR/'latest.pt').exists(): opts.update(architecture())
            self.save_cfg(hardware_revision=500,**opts)
            self.auto.update(ram=opts['ram_limit_gb'],cpu=50,gpu=opts['gpu_memory_percent'])
            self.auto_path.write_text(json.dumps(self.auto,ensure_ascii=False,indent=2),encoding='utf-8')
        from .intelligence_profiles import initial, hardware
        self.save_cfg(**initial(CKPT_DIR,self.cfg(),*hardware()))
        if self.auto.get("night_revision",0)<530:
            self.auto.update(night=True,night_revision=530)
            self.auto_path.write_text(json.dumps(self.auto,ensure_ascii=False,indent=2),encoding="utf-8")
        base=QWidget(); self.setCentralWidget(base); row=QHBoxLayout(base); row.setContentsMargins(10,10,10,10); row.setSpacing(8)
        self.sidebar=QWidget(); self.sidebar.setObjectName('sidebar'); self.sidebar.setFixedWidth(200); nav=QVBoxLayout(self.sidebar); nav.setContentsMargins(12,18,12,16); nav.setSpacing(5); nav.addWidget(self.label('JARVIS AI','brand')); nav.addWidget(self.label('Локальный помощник','muted')); nav.addSpacing(12); nav.addWidget(self.btn('＋ Новый чат',self.new_chat,True)); nav.addSpacing(12); row.addWidget(self.sidebar)
        body=QWidget(); outer=QVBoxLayout(body); outer.setContentsMargins(20,16,20,16); top=QHBoxLayout(); top.addWidget(self.btn('☰',lambda:self.sidebar.setVisible(not self.sidebar.isVisible()))); self.heading=self.label('Чат','heading'); top.addWidget(self.heading); self.help_button=self.btn("?",self.context_help); self.help_button.setFixedWidth(36); self.help_button.setToolTip("Справка по текущему разделу"); self.help_button.setAccessibleName("Справка по текущему разделу"); top.addWidget(self.help_button); top.addStretch(); self.status=self.label('● Готов','ready'); top.addWidget(self.status); outer.addLayout(top); self.stack=QStackedWidget(); outer.addWidget(self.stack,1); row.addWidget(body,1); self.pages={}; self.nav_buttons={}; self.nav_labels={}
        for name,fn in [('Чат',self.chat_section),('База знаний',self.knowledge_section),('Обучение',self.train_section),('Самообучение',self.auto_section),('Модель',self.model_section),('Мониторинг',self.monitor_section),('Настройки',self.settings_section),('Помощь',self.help_page)]:
            page=QWidget(); layout=QVBoxLayout(page); layout.setContentsMargins(0,12,0,0); layout.setSpacing(12); self.pages[name]=page; container=page
            if name in ('Обучение','Модель','Помощь'):
                container=QScrollArea(); container.setWidgetResizable(True); container.setWidget(page)
            self.pages[name]=container; self.stack.addWidget(container); fn(layout); display={'Обучение':'Обучение весов','Самообучение':'Центр развития','Модель':'Модели и качество'}.get(name,name); self.nav_labels[name]=display; b=self.btn(display,lambda n=name:self.show_page(n)); b.setObjectName('nav'); b.setCheckable(True); self.nav_buttons[name]=b
            if name in ('Обучение','Мониторинг','Настройки'):nav.addSpacing(10)
            nav.addWidget(b)
        nav.addStretch(); nav.addWidget(self.label('Локальная модель · 3.1.0-rc','muted')); self.show_page('Чат'); self.timer=QTimer(self); self.timer.timeout.connect(self.tick); self.timer.start(500); self.sync_controls(); self.apply_theme(self.cfg().get('ui_theme','dark'),persist=False)
        self.shortcuts=[]
        for key,fn in [('Ctrl+Return',self.dispatch_chat),('Ctrl+N',self.new_chat),('F1',self.context_help)]:
            shortcut=QShortcut(QKeySequence(key),self); shortcut.activated.connect(fn); self.shortcuts.append(shortcut)
    def apply_theme(self,theme,persist=True):
        theme=normalize_theme(theme)
        if persist:self.save_cfg(ui_theme=theme)
        QApplication.instance().setProperty('nexus_theme',theme)
        QApplication.instance().setStyleSheet(stylesheet(theme))
        for graph in (self.loss,self.auto_loss,self.resource_graph):graph.update()
        for journal in (self.log,self.auto_log):journal.refresh()
        self.render_chat()
    def label(self,text,kind=''):
        w=QLabel(text); w.setObjectName(kind); w.setWordWrap(True); return w
    def btn(self,text,fn,primary=False):
        b=QPushButton(text); b.clicked.connect(lambda checked=False:fn()); b.setObjectName('primary' if primary else ''); b.setAccessibleName(text); b.setToolTip(text); return b
    def cfg(self): return load_config()
    def save_cfg(self,**kw):
        c=self.cfg(); c.update(kw); __import__('nexus.stability',fromlist=['atomic_json']).atomic_json(CONFIG_PATH,c)
    def show_page(self,n):
        self.stack.setCurrentWidget(self.pages[n]); self.heading.setText(self.nav_labels.get(n,n))
        for name,b in self.nav_buttons.items(): b.setChecked(name==n)
        if n=='Чат' and self.chat_tabs.currentIndex()==1:self.refresh_history()
    def work(self,key,fn):
        if self.closing or key in self.busy or 'Автокопирование' in self.busy or 'Развитие' in self.busy: return
        self.busy.add(key)
        if key=='Чат': self.reason_view.setPlainText('Запрос принят. Выполняется обработка…')
        self.status.setText('● '+key)
        if self.auto['enabled'] and key in OPERATIONS:
            self.activity.begin(key,self.model_folder()/'latest.pt' if key=='Обучение' else None)
            self.auto_log.appendPlainText('Начат этап: '+key,'info')
        self.sync_controls()
        def run():
            try: self.events.result.emit(key,(True,fn()))
            except (Exception,SystemExit) as e: self.events.result.emit(key,(False,str(e)))
        worker=threading.Thread(target=run,daemon=False); self.workers[key]=worker; worker.start()
    def chat_page(self,l):
        self.chat_voice_status=self.label('Готов к голосовому диалогу','muted'); l.addWidget(self.chat_voice_status)
        self.chat=QTextBrowser(); self.chat.setOpenExternalLinks(False); self.chat.setMinimumHeight(190); self.chat.setObjectName('conversation'); l.addWidget(self.chat,1)
        self.reason_toggle=QCheckBox('Ход решения'); l.addWidget(self.reason_toggle); self.reason_view=QPlainTextEdit(); self.reason_view.setReadOnly(True); self.reason_view.setMaximumHeight(150); self.reason_view.hide(); self.reason_toggle.toggled.connect(self.reason_view.setVisible); l.addWidget(self.reason_view)
        self.entry=QPlainTextEdit(); self.entry.setPlaceholderText('Напишите сообщение… (Ctrl+Enter — отправить)'); self.entry.setFixedHeight(90); l.addWidget(self.entry)
        bar=QHBoxLayout(); self.chat_mode_box=QComboBox()
        for key,(title,desc) in CHAT_MODES.items():self.chat_mode_box.addItem(title,key)
        self.chat_mode_box.setCurrentIndex(self.chat_mode_box.findData(chat_mode(self.cfg().get('chat_mode'))))
        self.chat_mode_box.currentIndexChanged.connect(self.chat_mode_changed)
        bar.addWidget(self.chat_mode_box,1); self.chat_send=self.btn('Отправить  ↑',self.dispatch_chat,True); bar.addWidget(self.chat_send); l.addLayout(bar)
        self.chat_mode_hint=self.label(CHAT_MODES[self.chat_mode_box.currentData()][1],'muted'); l.addWidget(self.chat_mode_hint)
        tools=QGridLayout(); items=[('Прикрепить файл',self.document_answer),('Готовые файлы',lambda:self.open_dir(APP_HOME/'engineering_memory'/'artifacts')),('Микрофон',self.listen),('Голосовой диалог',self.open_voice_panel),('Остановить голос',self.stop_voice),('Копировать ответ',self.copy_last_answer)]
        for i,(name,fn) in enumerate(items):tools.addWidget(self.btn(name,fn),i//3,i%3)
        l.addLayout(tools); self.render_chat()
    def chat_mode_changed(self):
        key=chat_mode(self.chat_mode_box.currentData()); self.chat_mode_hint.setText(CHAT_MODES[key][1]);self.save_cfg(chat_mode=key)
    def dispatch_chat(self):
        if self.stack.currentWidget()!=self.pages.get('Чат') or self.chat_tabs.currentIndex()!=0 or self.busy or self.auto['enabled']:return
        if self.chat_mode_box.currentData()=='universal':self.universal_answer()
        else:self.send()
    def copy_last_answer(self):
        for role,answer in reversed(self.messages):
            if role=='NEXUS':QApplication.clipboard().setText(answer);return
    def document_answer(self):
        if self.busy or self.auto['enabled']:return
        paths,_=QFileDialog.getOpenFileNames(self,'Выберите до четырёх файлов','','Документы и изображения (*.pdf *.docx *.xlsx *.txt *.md *.png *.jpg *.jpeg *.webp *.bmp *.tiff)')
        if not paths:return
        if len(paths)>4:
            QMessageBox.warning(self,'Файлы','Выберите не более четырёх документов');return
        question,ok=QInputDialog.getMultiLineText(self,'Вопрос по документу','Обработка локально. Введите вопрос:',self.entry.toPlainText().strip() or 'Кратко опиши содержание документа')
        if not ok or not question.strip():return
        from .document_chat import answer_documents
        from .vision_chat import IMAGE_EXTENSIONS, answer_image
        images=[p for p in paths if Path(p).suffix.lower() in IMAGE_EXTENSIONS]
        if images and len(paths)!=1:
            QMessageBox.warning(self,'Файлы','Изображения анализируются по одному');return
        handler=answer_image if images else answer_documents
        target=paths[0] if images else paths
        preferred=self.cfg().get('ollama_model','') or self.cfg().get('local_teacher_model','')
        self.messages.append(('Вы','Файлы: '+', '.join(Path(p).name for p in paths)+' — '+question)); self.entry.clear(); self.render_chat()
        def run():
            value=handler(APP_HOME/'engineering_memory',target,question,preferred); self.store.remember('Файлы: '+', '.join(Path(p).name for p in paths)+' — '+question,value); return value
        self.work('Чат',run)
    def universal_answer(self):
        if self.busy or self.auto['enabled']:return
        self.send()
    def universal_study_report(self):
        if self.busy:return
        from .universal_core import study_report
        self.work('Инструмент',lambda:study_report(APP_HOME/'engineering_memory'))
    def render_chat(self):
        self.chat.setMarkdown('\n\n---\n\n'.join('### '+a+'\n\n'+b for a,b in recent_messages(self.messages)) if self.messages else '# Чем могу помочь?\n\nТвой персональный локальный ИИ.\n\nНапиши сообщение или используй микрофон.'); self.chat.verticalScrollBar().setValue(self.chat.verticalScrollBar().maximum())
    def new_chat(self):
        if 'Чат' in self.busy:return
        self.messages=[]; self.reason_view.clear(); self.render_chat(); self.show_page('Чат'); self.chat_tabs.setCurrentIndex(0)
    def send(self):
        if self.busy or self.auto['enabled']:return
        p=self.entry.toPlainText().strip()
        if not p:return
        self.entry.clear(); self.messages.append(('Вы',p)); self.render_chat()
        if p.lower() in ('покажи, что ты запомнил','покажи память'):
            from .intelligence import memories
            self.messages.append(('NEXUS','\n\n'.join(b for _,b in memories(self.store)) or 'Память пуста')); self.render_chat(); return
        if p.lower().startswith(('запомни, что ','запомни: ','запомни что ')):
            import hashlib
            self.store.add('Память пользователя: '+hashlib.sha256(p.encode()).hexdigest()[:16],p)
            self.messages.append(('NEXUS','Сохранено в базе знаний. Веса модели не изменены.')); self.render_chat(); return
        def answer():
            import torch
            from .cognitive_tools import tool_answer
            a=tool_answer(APP_HOME/'engineering_memory',p)
            if a is None:
                self.events.result.emit('chat_progress',(True,'Загрузка собственной модели NEXUS.'))
                ModelSession.load_model(self)
                from .cognitive_memory import approved_context, related_context
                evidence=approved_context(APP_HOME,p) or related_context(APP_HOME,p)
                context='\n'.join(a[:600] for a,_ in evidence)
                ids=self.tokenizer.encode(('Проверенные пользователем сведения: '+context+'\n' if context else '')+'Пользователь: '+p+'\nАссистент: ')
                if not ids:raise ValueError('Нет символов из словаря модели')
                with torch.no_grad():out=self.model.generate(torch.tensor([ids],device=next(self.model.parameters()).device),int(self.cfg().get('generate_tokens',160)))
                a=self.tokenizer.decode(out[0].tolist()[len(ids):]).split('Пользователь:')[0]
            self.store.remember(p,a); return a
        self.work('Чат',answer)
    def ollama_fits(self,c):
        from .smart_intelligence import available_model
        return available_model(c)
    def history_page(self,l):
        self.search=QLineEdit(); self.search.setPlaceholderText('Поиск по истории'); l.addWidget(self.search); self.history=QTextBrowser(); l.addWidget(self.history,1); self.history_timer=QTimer(self); self.history_timer.setSingleShot(True); self.history_timer.setInterval(250); self.history_timer.timeout.connect(self.refresh_history); self.search.textChanged.connect(lambda _:self.history_timer.start())
    def refresh_history(self):
        s=self.search.text().lower(); self.history.setPlainText('\n\n'.join('Вы: '+q+'\nNEXUS: '+a for q,a in self.store.history(500) if s in (q+' '+a).lower()))
    def train_page(self,l):
        self.loss=LossGraph(self.metrics); l.addWidget(self.loss)
        self.corpus_info=self.label(''); l.addWidget(self.corpus_info); self.refresh_files(); f=QFormLayout(); self.params={}
        for k,title in [('max_iters','Итерации'),('batch_size','Пакет данных за шаг'),('block_size','Контекст (токены)'),('eval_interval','Интервал оценки'),('eval_iters','Количество проверочных пакетов'),('n_embd','Размер внутреннего представления'),('n_head','Число блоков внимания'),('n_layer','Слои')]:
            w=QSpinBox(); w.setRange(1,100000 if k in ('max_iters','eval_interval') else 4096); w.setValue(self.cfg().get(k,8)); f.addRow(title,w); self.params[k]=w
        if (self.model_folder()/'latest.pt').exists():
            import torch
            try:
                from .runtime import checkpoint_config
                saved=checkpoint_config(self.model_folder()/'latest.pt')
                for k in ('block_size','n_embd','n_head','n_layer'):
                    self.params[k].setValue(saved[k]); self.params[k].setEnabled(False)
            except Exception as e: l.addWidget(self.label('Ошибка чтения архитектуры: '+str(e)))
        if self.cfg().get('intelligence_level',0):
            for k in ('block_size','n_embd','n_head','n_layer'): self.params[k].setEnabled(False)
        self.lr=QDoubleSpinBox(); self.lr.setDecimals(7); self.lr.setRange(0.0000001,1); self.lr.setValue(min(self.cfg().get('learning_rate',.0003),.0003) if self.cfg().get('learning_rate',.0003)>.01 else self.cfg().get('learning_rate',.0003)); f.addRow('Скорость обучения (learning rate)',self.lr); l.addLayout(f); r=QHBoxLayout(); self.train_start=self.btn('Начать обучение',self.train,True); self.train_stop=self.btn('Остановить обучение',self.stop_training); self.train_stop.setObjectName('stop'); r.addWidget(self.train_start); r.addWidget(self.train_stop); l.addLayout(r); self.train_progress=QProgressBar(); self.train_progress.setRange(0,1); l.addWidget(self.train_progress); self.log=Journal(); self.log.setReadOnly(True); l.addWidget(self.log,1)
    def refresh_files(self):
        self.corpus_count=len(corpus_paths(DATA_DIR)); self.corpus_info.setText(f'Источник: вся база знаний • {self.corpus_count} файлов')
    def add_corpus(self):
        if self.busy or self.auto['enabled']: return
        paths,_=QFileDialog.getOpenFileNames(self,'Материалы','','Текст (*.txt *.md)')
        for p in paths:
            src=Path(p); selected=self.selected_material(); dst=(selected if selected.is_dir() else selected.parent)/src.name
            if not dst.exists():shutil.copy2(src,dst)
        self.refresh_files(); self.refresh_library()
    def train(self,automatic=False,selected_paths=None):
        if (not automatic and self.auto['enabled']) or self.busy:return
        if not (selected_paths if selected_paths is not None else self.corpus_count):
            msg='Обучение не запущено: нет текстовых материалов.'
            self.log.appendPlainText(msg,'warning')
            if automatic:self.auto_wait(msg)
            return
        opts={k:w.value() for k,w in self.params.items()}; opts['learning_rate']=self.lr.value()
        if opts['n_embd']%opts['n_head']:
            msg='Размер внутреннего представления должен делиться на число голов'
            if automatic:self.set_auto(False,reason='Обучение не запущено: '+msg)
            else:QMessageBox.warning(self,'Параметры',msg)
            return
        if automatic:
            opts.update(cpu_threads=max(1,(os.cpu_count() or 1)*self.auto['cpu']//100),gpu_memory_percent=self.auto['gpu'],ram_limit_gb=self.auto['ram'])
        from .resources import ram_limit
        requested=opts.get('ram_limit_gb',self.cfg().get('ram_limit_gb',8))
        effective=ram_limit({'ram_limit_gb':requested})
        if requested and effective<requested:
            msg=f'Лимит ОЗУ: запрошено {requested} ГБ, доступно физически {effective:.2f} ГБ; применён {effective:.2f} ГБ.'
            self.log.appendPlainText(msg)
            if automatic:self.auto_log.appendPlainText(msg)
        if os.name=='nt' and not shutil.which('cl'): opts['compile_model']=False
        self.corpus_info.setText(f'Выбранный источник: {len(selected_paths)} файлов' if selected_paths is not None else f'Источник: вся база знаний • {self.corpus_count} файлов')
        opts["hybrid_gate"]=bool(automatic and self.auto.get("hybrid_gate",False))
        self.save_cfg(**opts); self.model=None; self.tokenizer=None; self.stop.clear(); self.auto_running=automatic; self.train_done=0; self.train_total=0; self.train_clock=time.monotonic(); self.train_progress.setFormat('%p%'); self.train_progress.setRange(0,0)
        def run():
            from . import train
            from .runtime import Redirect
            train.ROOT=APP_HOME; train.DATA=DATA_DIR; train.CKPT=self.model_folder(); old=sys.stdout
            try:
                sys.stdout=Redirect(self.q); return train.main(self.stop,paths=selected_paths,quality_gate=selected_paths is not None or (automatic and (self.auto.get('quality',True) or self.auto.get('hybrid_gate',False))),backup=self.auto.get('backup',True) if automatic else True,report=lambda e:self.q.put(("metric",e)))
            finally:sys.stdout=old
        self.work('Обучение',run)
    def auto_page(self,l):
        self.auto_state=self.label('Остановлено','activity'); l.addWidget(self.auto_state)
        buttons=QHBoxLayout()
        self.auto_start=self.btn('Начать самообучение',lambda:self.set_auto(True),True)
        self.auto_stop=self.btn('Остановить цикл',lambda:self.set_auto(False)); self.auto_stop.setObjectName('stop')
        buttons.addWidget(self.auto_start); buttons.addWidget(self.auto_stop); l.addLayout(buttons)
        self.auto_progress=QProgressBar(); self.auto_progress.setRange(0,1); self.auto_progress.setValue(0); self.auto_progress.setFormat('%p%'); l.addWidget(self.auto_progress)
        self.auto_status=self.label('Готов к запуску','muted'); l.addWidget(self.auto_status)
        self.auto_live=self.label('Нет активной операции','activity'); l.addWidget(self.auto_live)
        last=load_last(self.auto_last_path); self.auto_last=self.label('Последнее обучение: '+last[:500],'muted'); self.auto_last.setToolTip(last); l.addWidget(self.auto_last)
        self.auto_loss=LossGraph(self.metrics); l.addWidget(self.auto_loss)
        l.addWidget(self.label('График отражает последнюю серию вычислений, а не прогресс поиска. Начало нового обучения сбрасывает серию.','muted'))
        self.auto_log=Journal(); self.auto_log.setReadOnly(True); self.auto_log.setMinimumHeight(230); l.addWidget(self.auto_log)
        l.addWidget(self.btn('Индивидуальный план обучения',self.show_learning_plan))
        settings=QWidget(); settings_layout=QVBoxLayout(settings); toggle=self.btn('Настройки самообучения ▾',lambda:settings.setVisible(not settings.isVisible())); l.addWidget(toggle); l.addWidget(settings); settings.hide(); l=settings_layout
        self.topics=QLineEdit(self.auto['topics']); l.addWidget(self.label('Темы через запятую')); l.addWidget(self.topics); self.auto_checks={}
        for k,t in [('web','Интернет-поиск и сбор открытых материалов'),('learn','Обучение нейросети'),('quality','Проверка качества обучения'),('hybrid_gate','Смысловая и интернет-проверка новых весов (Ollama)'),('night','Разрешить ночью (23–07)'),('backup','Резервная копия весов'),('sft','Чередовать обучение с SFT'),('evaluate','Оценивать сохранённую модель после обучения'),('alice','Алиса: автоматический сбор ответов для проверки'),('local_dialogue','Ollama: автоматический диалог с учеником (проверка материалов)'),('curriculum','Учебная программа: от определений к задачам'),('alice_dialogue','Алиса: двусторонний диалог (эксперимент)'),('extra_sources','Дополнительные API: arXiv, GitHub, Stack Exchange, Microsoft Learn'),('auto_hf','Автозагрузка выбранного датасета Hugging Face'),('weak_topics','Приоритет слабых тем по результатам оценки'),('study_evidence','Проверять ответы Ollama по прочитанным веб-источникам'),('verified_math','Автоимпорт независимо проверенных арифметических ответов')]:
            w=QCheckBox(t); w.setChecked(self.auto.get(k,k not in ('alice','local_dialogue','verified_math','extra_sources','auto_hf','alice_dialogue','hybrid_gate'))); l.addWidget(w); self.auto_checks[k]=w
        self.hf_spec=QLineEdit(self.auto.get('hf_spec','d0rj/alpaca-cleaned-ru | default | train')); l.addWidget(self.label('Hugging Face: dataset | config | split')); l.addWidget(self.hf_spec); self.auto_limits={}; form=QFormLayout()
        for k,title,maximum in [('cpu','Потоки процессора, %',100),('gpu','Видеопамять, %',100),('ram','Оперативная память, ГБ (мягкий лимит)',1024)]:
            w=QSpinBox(); w.setRange(1,maximum); w.setValue(self.auto[k]); form.addRow(title,w); self.auto_limits[k]=w
        self.interval=QSpinBox(); self.interval.setRange(1,1440); self.interval.setValue(self.auto['minutes']); form.addRow('Интервал, минут',self.interval); l.addLayout(form)
        import psutil
        l.addWidget(self.label(f'Физическая ОЗУ: {psutil.virtual_memory().total/2**30:.2f} ГБ. Лимит автоматически ограничивается физической памятью.','muted'))
        l.addStretch()
    def internet_history(self):
        from .internet_engine import history
        from PySide6.QtWidgets import QDialog, QVBoxLayout, QPlainTextEdit
        d=QDialog(self); d.setWindowTitle("История интернет-поиска"); d.resize(850,500)
        l=QVBoxLayout(d); t=QPlainTextEdit(history(DATA_DIR)); t.setReadOnly(True); l.addWidget(t); d.exec()
    def sync_controls(self):
        enabled=bool(self.auto['enabled'])
        kind='working' if self.busy else ('waiting' if enabled else 'ready')
        if self.status.objectName()!=kind:
            self.status.setObjectName(kind); self.status.style().unpolish(self.status); self.status.style().polish(self.status)
        if not self.busy:self.status.setText('● Самообучение включено' if enabled else '● Готов')
        self.chat_send.setEnabled(not self.busy and not enabled); self.chat_mode_box.setEnabled(not self.busy and not enabled)
        training='Обучение' in self.busy
        collecting=bool(self.busy & {'Сбор знаний','Алиса','Диалог учителя'})
        draining=not enabled and (collecting or (training and self.auto_running))
        self.auto_start.setEnabled(not enabled and not self.busy and not self.ev_schedule)
        for w in [self.topics,self.hf_spec,self.interval,*self.auto_checks.values(),*self.auto_limits.values()]: w.setEnabled(not enabled and not draining)
        self.auto_stop.setEnabled(enabled)
        self.train_start.setEnabled(not enabled and not draining and not self.busy)
        self.train_stop.setEnabled(training and not self.stop.is_set())
        if draining: state='Остановка… текущая операция безопасно завершается'
        elif not enabled: state='Остановлено'
        elif 'Алиса' in self.busy: state='Работает • запрос к Алисе'
        elif 'Диалог учителя' in self.busy: state='Работает • диалог с учителем'
        elif 'Проверка учителя' in self.busy: state='Проверяю доступность установленной модели'
        elif 'Оценка' in self.busy and self.auto_running: state='Работает • оценка сохранённой модели'
        elif collecting: state='Работает • поиск информации'
        elif training and self.auto_running: state='Работает • обучение нейросети'
        else: state='Самообучение включено • ожидание следующего этапа'
        if self.auto_state.text()!=state:self.auto_state.setText(state)
        active=collecting or (training and self.auto_running) or (enabled and bool(self.busy & {'Проверка учителя','Оценка'}))
        if active and not training:
            self.auto_progress.setRange(0,0); self.auto_progress.setFormat('Выполняется этап…')
        elif training and self.auto_running:
            self.auto_progress.setRange(0,self.train_progress.maximum())
            self.auto_progress.setValue(self.train_progress.value()); self.auto_progress.setFormat(self.train_progress.format())
        elif not active and self.auto_progress.maximum()==0:
            self.auto_progress.setRange(0,1); self.auto_progress.setValue(0); self.auto_progress.setFormat('%p%')
    def stop_training(self):
        if self.auto_running:self.set_auto(False)
        else:self.stop.set(); self.sync_controls()
    def set_auto(self,on,reason=None):
        if on and (self.auto['enabled'] or self.busy or self.ev_schedule):return
        if on and self.downloads.blocks_learning():
            msg='Самообучение не запущено: есть незавершённые загрузки учителей. Продолжите загрузки или очистите очередь.'
            self.auto_status.setText(msg); self.auto_log.appendPlainText(msg,'warning'); return
        if on and self.auto_checks['alice'].isChecked():
            if QMessageBox.question(self,'Алиса','Подтверждаете, что правила сервиса разрешают автоматические запросы? Ответы будут ожидать отдельной проверки перед обучением.')!=QMessageBox.StandardButton.Yes:return
        if on and not (self.auto_checks['web'].isChecked() or self.auto_checks['learn'].isChecked() or self.auto_checks['alice'].isChecked() or self.auto_checks['local_dialogue'].isChecked() or self.auto_checks['auto_hf'].isChecked() or self.auto_checks['extra_sources'].isChecked()):
            self.auto_status.setText('Выберите поиск материалов или обучение нейросети.');return
        self.auto.update({k:w.isChecked() for k,w in self.auto_checks.items()}); self.auto.update({k:w.value() for k,w in self.auto_limits.items()}); self.auto.update(enabled=on,topics=self.topics.text(),hf_spec=self.hf_spec.text(),minutes=self.interval.value()); self.auto_path.write_text(json.dumps(self.auto,ensure_ascii=False,indent=2),encoding='utf-8'); self.auto_status.setText('Включено' if on else 'Остановлено'); self.next_auto=0
        if on:
            self.auto_progress.setRange(0,1); self.auto_progress.setValue(0)
            self.collect_stop.clear(); self.auto_pending=True; self.collected_ready=False; self.auto_teacher_verified=False; self.auto_ready_announced=False; self.auto_force_corpus=False; self.auto_wait_reason='Подготовка запуска'
            self.auto_log.appendPlainText('Запрошен запуск самообучения; проверка готовности.','info')
            if not self.auto['night'] and not 7<=datetime.datetime.now().hour<23:self.auto_status.setText('Ожидание 07:00 — ночное обучение выключено')
        else:
            self.collect_stop.set(); self.auto_pending=False; self.collected_ready=False; self.auto_eval_pending=False
            if self.auto_running:self.stop.set()
            self.auto_status.setText('Запрошена остановка; новые операции не запускаются' if self.busy & {'Сбор знаний','Обучение','Алиса','Диалог учителя'} else 'Самообучение остановлено')
            self.auto_log.appendPlainText(reason or 'Остановка запрошена пользователем.','warning')
            if reason:self.auto_status.setText(reason)
        self.sync_controls()
    def knowledge_page(self,l):
        l.addWidget(self.label('Локальная база знаний — поиск по сохранённым материалам')); l.addWidget(self.btn('Импорт документов',self.import_docs,True)); self.query=QLineEdit(); self.query.setPlaceholderText('Поиск в базе'); l.addWidget(self.query); l.addWidget(self.btn('Найти',lambda:self.work('Поиск',lambda:self.store.search(self.query_text)))); self.query.textChanged.connect(lambda t:setattr(self,'query_text',t)); self.query_text=''; self.knowledge=QPlainTextEdit(); self.knowledge.setReadOnly(True); l.addWidget(self.knowledge,1)
        r=QHBoxLayout(); r.addWidget(self.btn('Добавить TXT / MD',self.add_corpus)); r.addWidget(self.btn('Создать папку',self.create_knowledge_folder)); r.addWidget(self.btn('Обновить',self.refresh_library)); l.addLayout(r)
        self.library=QTreeWidget(); self.library.setHeaderLabels(['Материал','Тип']); self.library.setMinimumHeight(260); l.addWidget(self.library,1)
        self.library.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu); self.library.customContextMenuRequested.connect(self.knowledge_menu); self.library.itemDoubleClicked.connect(self.preview_material); self.library.itemExpanded.connect(self.expand_library); self.refresh_library()
    def refresh_library(self):
        self.library.setUpdatesEnabled(False)
        try:
            self.library.clear(); self.fill_library(self.library,DATA_DIR.resolve())
        finally:self.library.setUpdatesEnabled(True)
    def fill_library(self,parent,folder):
        try:paths=sorted(folder.iterdir(),key=lambda p:(not p.is_dir(),p.name.casefold()))
        except OSError:return
        for p in paths:
            try:
                if p.is_symlink() or getattr(p.lstat(),'st_file_attributes',0)&1024 or not (p.is_dir() or p.suffix.lower() in ('.txt','.md')):continue
                isdir=p.is_dir(); item=QTreeWidgetItem(parent,[p.name,'Папка' if isdir else p.suffix.upper()[1:]])
                item.setData(0,Qt.ItemDataRole.UserRole,str(p))
                if isdir:item.setChildIndicatorPolicy(QTreeWidgetItem.ChildIndicatorPolicy.ShowIndicator)
            except OSError:continue
    def expand_library(self,item):
        path=Path(item.data(0,Qt.ItemDataRole.UserRole))
        if item.data(0,int(Qt.ItemDataRole.UserRole)+1):return
        if path.is_dir() and not path.is_symlink():
            self.fill_library(item,path); item.setData(0,int(Qt.ItemDataRole.UserRole)+1,True)
            if not item.childCount():item.setChildIndicatorPolicy(QTreeWidgetItem.ChildIndicatorPolicy.DontShowIndicator)
    def selected_material(self):
        item=self.library.currentItem(); return Path(item.data(0,Qt.ItemDataRole.UserRole)) if item else DATA_DIR.resolve()
    def knowledge_change(self,fn):
        if self.busy or self.auto['enabled']:
            QMessageBox.information(self,'База знаний','Сначала остановите обучение и дождитесь завершения операций.'); return
        try: fn(); self.refresh_library(); self.refresh_files()
        except Exception as e: QMessageBox.warning(self,'База знаний',str(e))
    def create_knowledge_folder(self):
        from .knowledge_explorer import create_folder
        p=self.selected_material(); parent=p if p.is_dir() else p.parent
        name,ok=QInputDialog.getText(self,'Новая папка','Название')
        if ok: self.knowledge_change(lambda:create_folder(DATA_DIR,parent,name))
    def knowledge_menu(self,pos):
        from .knowledge_explorer import relocate
        item=self.library.itemAt(pos); menu=QMenu(self)
        if item: self.library.setCurrentItem(item)
        menu.addAction('Создать папку',self.create_knowledge_folder)
        if item:
            p=self.selected_material()
            menu.addAction('Обучить на выбранном источнике',lambda:self.train_selection(p,False))
            menu.addAction('SFT на выбранном источнике',lambda:self.train_selection(p,True))
            if p.is_file(): menu.addAction('Просмотреть',lambda:self.preview_material(item))
            def rename():
                name,ok=QInputDialog.getText(self,'Переименование','Новое имя',text=p.name)
                if ok: self.knowledge_change(lambda:relocate(DATA_DIR,p,p.parent,name))
            def move():
                dest=QFileDialog.getExistingDirectory(self,'Папка назначения',str(DATA_DIR))
                if dest: self.knowledge_change(lambda:relocate(DATA_DIR,p,Path(dest)))
            menu.addAction('Переименовать',rename); menu.addAction('Переместить',move)
            menu.addAction('Открыть в проводнике',lambda:QDesktopServices.openUrl(QUrl.fromLocalFile(str(p if p.is_dir() else p.parent))))
        menu.exec(self.library.viewport().mapToGlobal(pos))
    def train_selection(self,p,sft=False):
        if self.busy or self.auto['enabled']:
            QMessageBox.information(self,'Обучение','Остановите самообучение и дождитесь завершения операций.'); return
        from .knowledge_explorer import training_files
        try: selected=training_files(DATA_DIR,p)
        except (ValueError,OSError) as e:
            QMessageBox.warning(self,'Источник обучения',str(e)); return
        mode='SFT' if sft else 'Обычное обучение'
        if QMessageBox.question(self,mode,f'{p.name}: {len(selected)} файлов. Продолжить обучение текущей модели?')!=QMessageBox.StandardButton.Yes:return
        self.show_page('Обучение')
        self.log.appendPlainText(f'{mode}: выбранный источник {p.name}, файлов {len(selected)}')
        if sft:self.train_sft(selected_paths=selected)
        else:self.train(selected_paths=selected)
    def preview_material(self,item,*args):
        p=Path(item.data(0,Qt.ItemDataRole.UserRole))
        if p.is_dir(): return
        try: self.knowledge.setPlainText(read_text(p)[:50000])
        except Exception as e: self.knowledge.setPlainText(str(e))
    def import_docs(self):
        paths,_=QFileDialog.getOpenFileNames(self,'Документы','','Все файлы (*)')
        if paths:
            def run():
                from .file_intake import inspect_file
                results=[]
                for p in paths:
                    try:
                        body=inspect_file(p); self.store.add(p,body)
                        if Path(p).suffix.lower() not in ('.exe','.dll','.zip'): save_import(DATA_DIR,Path(p).stem,body)
                        from .intelligence import code_topic
                        topic=code_topic(p); related=self.store.search(topic,3) if topic else []
                        results.append(Path(p).name+': добавлен в базу'+ ('\nСвязанные материалы: '+', '.join(x[0] for x in related) if related else ('\nТема документации: '+topic if topic else '')))
                    except Exception as e: results.append(Path(p).name+': '+str(e))
                return '\n'.join(results)
            self.work('Импорт',run)
    def voice_page(self,l):
        l.addWidget(self.label('Распознавание речи (Vosk)','heading')); self.voice_model=QComboBox(); [self.voice_model.addItem(v,k) for k,v in MODELS.items()]; self.voice_model.setCurrentIndex(max(0,self.voice_model.findData(self.cfg().get('voice_model',DEFAULT)))); l.addWidget(self.voice_model); self.voice_model.currentIndexChanged.connect(lambda:self.save_cfg(voice_model=self.voice_model.currentData())); l.addWidget(self.btn('Скачать модель',lambda:self.download_voice(None),True)); l.addWidget(self.btn('Импорт ZIP',self.voice_zip)); self.voice_info=self.label('Выберите модель. При ошибке сети можно импортировать ZIP.','muted'); l.addWidget(self.voice_info); l.addWidget(self.label('Озвучивание и режим разговора','heading')); self.speech=QCheckBox('Озвучивать ответы'); self.speech.setChecked(self.cfg().get('voice_speech',True)); self.speech.toggled.connect(lambda v:self.save_cfg(voice_speech=v)); l.addWidget(self.speech); self.loop=QCheckBox('Непрерывный диалог'); self.loop.setChecked(self.cfg().get('voice_loop',False)); self.loop.toggled.connect(lambda v:self.save_cfg(voice_loop=v)); l.addWidget(self.loop); self.tts=QComboBox(); self.tts.addItem('Автоматически',None); l.addWidget(self.tts); l.addWidget(self.btn('Загрузить список голосов Windows',self.load_voices)); self.silence=QDoubleSpinBox(); self.silence.setRange(.5,10); self.silence.setValue(self.cfg().get('voice_silence',2)); l.addWidget(self.label('Пауза после речи, секунд')); l.addWidget(self.silence); self.threshold=QSpinBox(); self.threshold.setRange(30,10000); self.threshold.setValue(self.cfg().get('voice_threshold',350)); l.addWidget(self.label('Чувствительность микрофона (порог громкости)')); l.addWidget(self.threshold); l.addWidget(self.btn('Сохранить голосовые настройки',lambda:self.save_cfg(voice_silence=self.silence.value(),voice_threshold=self.threshold.value(),tts_voice=self.tts.currentData()))); l.addWidget(self.label('Проверка и управление голосом','heading')); l.addWidget(self.btn('Проверить микрофон',self.test_microphone)); l.addWidget(self.btn('Проверить озвучивание',self.test_speech)); l.addWidget(self.btn('Записать один вопрос',self.listen)); l.addWidget(self.btn('Остановить голос',self.stop_voice)); l.addWidget(self.label('Нейронная речь и дополнительные настройки','heading')); l.addWidget(self.btn('Нейронные голосовые настройки',self.neural_voice_settings)); l.addWidget(self.btn('Скачать выбранный Whisper',self.download_whisper)); l.addWidget(self.btn('Менеджер голосов Piper',self.piper_manager)); headset=QCheckBox('Экспериментальное перебивание (только наушники)'); headset.setChecked(self.cfg().get('voice_headset_interrupt',False)); headset.toggled.connect(lambda v:self.save_cfg(voice_headset_interrupt=v)); l.addWidget(headset); vad=QCheckBox('Silero VAD для Whisper (необязательно)'); vad.setChecked(self.cfg().get('voice_neural_vad',False)); vad.toggled.connect(lambda v:self.save_cfg(voice_neural_vad=v)); l.addWidget(vad); noise=QCheckBox('Ослабление тихого фонового шума (экспериментально)'); noise.setChecked(self.cfg().get('voice_noise_gate',False)); noise.toggled.connect(lambda v:self.save_cfg(voice_noise_gate=v)); l.addWidget(noise); l.addWidget(self.btn('Выбрать аудиоустройства',self.voice_devices)); l.addWidget(self.btn('Калибровка микрофона (3 секунды тишины)',self.audio_calibration)); l.addWidget(self.btn('Диагностика аудио',self.audio_diagnostics)); l.addWidget(self.btn('Whisper CPU / CUDA',self.audio_compute)); l.addWidget(self.label('Whisper сохраняет начало перебивания; Vosk требует повторения. Подавление эха не реализовано.','muted')); l.addStretch()
    def piper_manager(self):
        if self.busy or self.voice_session or self.auto['enabled']:return
        from .piper_manager import VOICES, install, verify, remove, report, folder
        root=APP_HOME/'voice_models'/'piper'
        actions=['Скачать голос','Выбрать установленный голос','Удалить голос','Проверить модели и размер']
        action,ok=QInputDialog.getItem(self,'Piper', 'Действие',actions,0,False)
        if not ok:return
        if action==actions[3]:self.work('Инструмент',lambda:report(root)); return
        names=list(VOICES); label,ok=QInputDialog.getItem(self,'Piper','Голос',list(VOICES.values()),0,False)
        if not ok:return
        name=names[list(VOICES.values()).index(label)]
        if action==actions[0]:
            self.work('Загрузка голоса',lambda:str(install(root,name,lambda msg:self.events.result.emit('voice_progress',(True,msg)))))
        elif action==actions[1]:
            if not verify(root,name):QMessageBox.warning(self,'Piper','Сначала скачайте исправную модель'); return
            from .neural_voice import bundled_piper
            if bundled_piper():
                self.save_cfg(piper_exe='',piper_model=str(folder(root,name)/(name+'.onnx')),voice_tts_backend='piper'); return
            exe=self.cfg().get('piper_exe','') or shutil.which('piper') or ''
            if not Path(exe).is_file():exe,_=QFileDialog.getOpenFileName(self,'Выберите установленный Piper','','Executable (*.exe);;All files (*)')
            if exe:self.save_cfg(piper_exe=exe,piper_model=str(folder(root,name)/(name+'.onnx')),voice_tts_backend='piper')
        elif QMessageBox.question(self,'Piper','Удалить выбранный голос?')==QMessageBox.Yes:
            try:remove(root,name,self.cfg().get('piper_model',''))
            except Exception as exc:QMessageBox.warning(self,'Piper',str(exc))
    def voice_devices(self):
        if self.busy:return
        try:
            import sounddevice as sd
            devices=sd.query_devices()
            updates={}
            for direction,field in [('input','voice_input_device'),('output','voice_output_device')]:
                ids=[None]+[i for i,d in enumerate(devices) if d['max_'+direction+'_channels']>0]
                labels=['Системное устройство']+[f"{i}: {devices[i]['name']}" for i in ids[1:]]
                current=self.cfg().get(field)
                label,ok=QInputDialog.getItem(self,'Аудиоустройства', 'Микрофон' if direction=='input' else 'Динамики (Piper)',labels,ids.index(current) if current in ids else 0,False)
                if not ok:return
                updates[field]=ids[labels.index(label)]
            self.save_cfg(**updates)
        except Exception as exc:QMessageBox.warning(self,'Аудиоустройства',str(exc))
    def neural_voice_settings(self):
        from .neural_voice import WHISPER_MODELS
        c=self.cfg()
        backend,ok=QInputDialog.getItem(self,'Распознавание','Движок',['vosk','whisper'],int(c.get('voice_stt_backend')=='whisper'),False)
        if not ok:return
        name,ok=QInputDialog.getItem(self,'Whisper','Модель',list(WHISPER_MODELS),2,False)
        if not ok:return
        tts,ok=QInputDialog.getItem(self,'Озвучивание','Движок',['windows','piper'],int(c.get('voice_tts_backend')=='piper'),False)
        if not ok:return
        exe=c.get('piper_exe',''); model=c.get('piper_model','')
        if tts=='piper':
            from .neural_voice import bundled_piper
            if bundled_piper():exe=''
            else:
                exe,_=QFileDialog.getOpenFileName(self,'Piper executable',exe)
                if not exe:return
            model,_=QFileDialog.getOpenFileName(self,'Piper ONNX',model,'ONNX (*.onnx)')
            if not model:return
        rate,ok=QInputDialog.getInt(self,'Скорость','Скорость речи',int(c.get('voice_rate',175)),80,300)
        if ok:self.save_cfg(voice_stt_backend=backend,whisper_model=name,voice_tts_backend=tts,piper_exe=exe,piper_model=model,voice_rate=rate)
    def download_whisper(self):
        if self.busy or self.auto['enabled']:return
        from .neural_voice import whisper_model
        name=self.cfg().get('whisper_model','small')
        self.work('Загрузка голоса',lambda:whisper_model(name,APP_HOME/'voice_models'/'whisper',True) and name)
    def voice_zip(self):
        p,_=QFileDialog.getOpenFileName(self,'Модель','','ZIP (*.zip)');
        if p:self.download_voice(p)
    def download_voice(self,p):
        name=self.voice_model.currentData()
        def run():
            for i in range(1 if p else 3):
                try: install(APP_HOME/'voice_models',name,p,lambda s:self.events.result.emit('voice_progress',(True,s))); return name
                except Exception:
                    if p or i==2:raise
                    time.sleep(2)
        self.work('Загрузка голоса',run)
    def open_voice_panel(self):
        from .qt_voice_panel import VoicePanel
        if not hasattr(self,"voice_panel"): self.voice_panel=VoicePanel(self)
        self.voice_panel.showFullScreen()
        if not self.voice_session: self.start_voice_session()
    def start_voice_session(self):
        if self.busy or self.auto['enabled']:
            self.voice_info.setText('Остановите самообучение и дождитесь завершения задач.'); self.chat_voice_status.setText(self.voice_info.text()); return
        self.voice_session=True; self.loop.setChecked(True); self.listen()
    def listen(self):
        if self.closing or self.auto['enabled']: return
        if self.busy & {'Обучение','Чат','Микрофон','Озвучивание','Тест микрофона','Тест голоса'}:
            self.voice_info.setText('Дождитесь завершения активной задачи.'); return
        c=self.cfg(); folder=APP_HOME/'voice_models'/(c.get('voice_model') or DEFAULT)
        if c.get('voice_stt_backend')!='whisper' and not ready(folder):self.show_page('Настройки'); self.settings_tabs.setCurrentIndex(2); self.voice_session=False; self.voice_info.setText('Сначала скачайте модель.'); self.chat_voice_status.setText(self.voice_info.text()); return
        if c.get('voice_stt_backend')=='whisper':
            from .neural_voice import listen_whisper
            initial=b''.join(self.voice_capture); self.voice_capture.clear()
            if self.voice_session and self.voice_source is None:
                from .unified_audio import SessionInput
                self.voice_source=SessionInput(c.get('voice_input_device'))
            self.voice_stop.clear(); self.work('Микрофон',lambda:listen_whisper(c.get('whisper_model','small'),APP_HOME/'voice_models'/'whisper',c.get('voice_silence',2),self.voice_stop,lambda msg:self.events.result.emit('voice_progress',(True,msg)),c.get('voice_threshold',350),c.get('voice_neural_vad',False),c.get('voice_input_device'),initial,c.get('voice_noise_gate',False),self.voice_source,c.get('whisper_compute','cpu'),c.get('voice_language') or None)); return
        from .voice import listen
        self.voice_stop.clear(); self.voice_info.setText('Загрузка модели…'); self.work('Микрофон',lambda:listen(folder,c.get('voice_silence',2),self.voice_stop,status=lambda msg:self.events.result.emit('voice_progress',(True,msg)),threshold=c.get('voice_threshold',350),device=c.get('voice_input_device'),partial=lambda msg:self.events.result.emit('voice_progress',(True,'Распознаю: '+msg))))
    def close_voice_source(self):
        source,self.voice_source=self.voice_source,None
        if source:source.close()
    def audio_diagnostics(self):
        from .unified_audio import diagnostics
        if not self.busy:self.work("Инструмент",lambda:diagnostics(self.cfg()))
    def audio_calibration(self):
        from .unified_audio import calibrate
        if not self.busy and not self.voice_session:self.work("Калибровка",lambda:calibrate(self.cfg().get("voice_input_device")))
    def audio_compute(self):
        mode,ok=QInputDialog.getItem(self,"Whisper","Устройство (CUDA требует совместимых библиотек)",["cpu","cuda","auto"],0,False)
        if ok:self.save_cfg(whisper_compute=mode)
    def test_microphone(self):
        from .voice import microphone_test
        if self.busy & {'Микрофон','Озвучивание','Тест голоса'}:return
        self.voice_info.setText('Говорите в микрофон в течение секунды…'); self.work('Тест микрофона',lambda:microphone_test(self.cfg().get('voice_input_device')))
    def test_speech(self):
        from .neural_voice import speak_config
        if self.busy & {'Микрофон','Озвучивание','Тест микрофона'}:return
        self.work('Тест голоса',lambda:speak_config('Проверка голосового модуля Нексус.',self.cfg()))
    def monitor_page(self,l):
        from .qt_graph import ResourceGraph
        self.resource_history=ResourceHistory(); self.resource_graph=ResourceGraph(self.resource_history)
        l.addWidget(self.label('История нагрузки • около 4 минут','heading')); l.addWidget(self.resource_graph)
        self.meters={}
        for n in ('CPU','RAM','GPU'):
            l.addWidget(self.label({'CPU':'Процессор','RAM':'Оперативная память','GPU':'Видеокарта'}[n])); w=QProgressBar(); w.setRange(0,100); w.setMinimumHeight(24); l.addWidget(w); self.meters[n]=w
        self.gpu_info=self.label('Видеокарта: нет данных'); l.addWidget(self.gpu_info); self.process_info=self.label('Память приложения: нет данных','muted'); l.addWidget(self.process_info); l.addWidget(self.btn('Отчёт производительности интерфейса',self.ui_performance_report)); l.addStretch()
    def hardware_page(self,l):
        from .profiles import benchmark as probe
        l.addWidget(self.btn('Диагностика ускорения',lambda:self.work('Диагностика',probe) if not self.busy & {'Обучение','Чат'} else None,True)); self.hw=QPlainTextEdit(); self.hw.setReadOnly(True); l.addWidget(self.hw,1); l.addWidget(self.btn('Применить проверенные ускорители',self.apply_hw)); self.hw_result={}
        self.profile_box=QComboBox()
        for label,key in [('Экономичный','eco'),('Сбалансированный','balanced'),('Максимальный','max')]: self.profile_box.addItem(label,key)
        self.profile_box.setCurrentIndex(max(0,self.profile_box.findData(self.cfg().get('hardware_profile','balanced')))); l.addWidget(self.profile_box); l.addWidget(self.btn('Применить профиль нагрузки',self.apply_profile,True))
    def apply_profile(self):
        if self.busy or self.auto['enabled']: return
        from .profiles import profile
        opts=profile(self.profile_box.currentData())
        if os.name=='nt' and not shutil.which('cl'): opts['compile_model']=False
        self.save_cfg(**opts); self.model=None
        for k,w in self.limits.items():
            if k in opts:w.setValue(opts[k])
        for k,w in self.advanced_checks.items():
            if k in opts:w.setChecked(opts[k])
        self.params['batch_size'].setValue(opts['batch_size']); self.device.setCurrentIndex(self.device.findData(opts['device']))
        self.auto_limits['ram'].setValue(opts['ram_limit_gb']); self.auto_limits['gpu'].setValue(opts['gpu_memory_percent']); self.auto_limits['cpu'].setValue(max(1,round(opts['cpu_threads']*100/(os.cpu_count() or 1))))
        self.status.setText('● Профиль применён')
    def apply_hw(self):
        if self.hw_result and 'Обучение' not in self.busy:self.save_cfg(flash_attention=bool(self.hw_result.get('Flash Attention 2')),adaptive_resources=True)
    def model_folder(self):
        from .intelligence_profiles import slot
        return slot(CKPT_DIR,self.cfg().get('intelligence_level',0))
    def intelligence_preview(self):
        from .intelligence_profiles import options, NAMES, RAM, hardware, recommend
        level=self.intelligence_slider.value(); cfg=options(level); ram,threads,cuda=hardware()
        self.intelligence_info.setText(f'{NAMES[level-1]} • {level}/5 | Слои: {cfg["n_layer"]}, контекст: {cfg["block_size"]}, словарь до {cfg["vocab_target"]}\nОЗУ: {ram:.1f} ГБ, потоков: {threads}. Рекомендуемый уровень: {recommend(ram,threads,cuda)}. Ориентир ОЗУ: {RAM[level-1]} ГБ. '+('Повышенная нагрузка; возможна нехватка памяти.' if level>recommend(ram,threads,cuda) else 'Подходит для экспериментального обучения.'))
    def switch_intelligence(self,level):
        if self.busy or self.auto['enabled']:
            QMessageBox.information(self,'Интеллект','Остановите обучение и дождитесь завершения задач.'); return
        from .intelligence_profiles import options, slot
        if QMessageBox.question(self,'Интеллект','Переключить модель? Старые веса сохранятся. Новая модель требует обучения.')!=QMessageBox.StandardButton.Yes:return
        cfg=options(level) if level else {'intelligence_level':0,'vocab_target':384}
        folder=slot(CKPT_DIR,level)
        if (folder/'latest.pt').exists():
            import torch
            try:
                from .runtime import checkpoint_config
                saved=checkpoint_config(folder/'latest.pt')
                cfg.update({k:saved[k] for k in ('block_size','n_embd','n_head','n_layer','dropout')})
            except Exception as e:
                QMessageBox.warning(self,'Интеллект',str(e));return
        elif level==0:
            QMessageBox.information(self,'Интеллект','Старые веса отсутствуют.');return
        if level!=self.cfg().get('intelligence_level',0) and (self.model_folder()/'latest.pt').exists():
            from .evaluation_engine import backup_checkpoint
            try: backup_checkpoint(self.model_folder())
            except Exception as e:
                QMessageBox.warning(self,'Резервная копия',str(e)); return
        self.save_cfg(**cfg); self.model=None; self.tokenizer=None
        for k,w in self.params.items():
            if k in cfg:w.setValue(cfg[k])
            if k in ('block_size','n_embd','n_head','n_layer'):w.setEnabled(False)
        if 'learning_rate' in cfg:self.lr.setValue(cfg['learning_rate'])
        if 'gradient_accumulation' in cfg:self.limits['gradient_accumulation'].setValue(cfg['gradient_accumulation'])
        self.intelligence_active.setText('Активная модель: '+str(level or 'Исходная'))
        self.metrics.reset(); self.loss.update(); self.auto_loss.update()
    def evolution_status(self):
        from .evolution_engine import assess
        from .intelligence_profiles import hardware
        import psutil
        return assess(CKPT_DIR,self.cfg().get('intelligence_level',0),*hardware(),psutil.virtual_memory().available/2**30)
    def evolution_check(self):
        if self.busy or self.auto['enabled']:
            QMessageBox.information(self,'Развитие','Остановите самообучение и дождитесь завершения задач.'); return
        r=self.evolution_status(); self.evolution_info.setText(r['reason'])
        if r['ready']:
            self.intelligence_slider.setValue(r['target']); self.switch_intelligence(r['target'])
    def model_page(self,l):
        c=self.cfg()
        from .intelligence_profiles import hardware, recommend
        l.addWidget(self.label('Размер и профиль модели','heading'))
        self.intelligence_active=self.label('Активная модель: '+str(c.get('intelligence_level') or 'Исходная')); l.addWidget(self.intelligence_active)
        self.intelligence_slider=QSlider(Qt.Orientation.Horizontal); self.intelligence_slider.setRange(1,5); self.intelligence_slider.setValue(c.get('intelligence_level') or recommend(*hardware())); l.addWidget(self.intelligence_slider)
        l.addWidget(self.label('1 — компактный                                  5 — ресурсоёмкий','muted'))
        self.intelligence_info=self.label(''); l.addWidget(self.intelligence_info); self.intelligence_slider.valueChanged.connect(self.intelligence_preview); self.intelligence_preview()
        l.addWidget(self.btn('Переключить профиль модели',lambda:self.switch_intelligence(self.intelligence_slider.value()),True))
        l.addWidget(self.btn('Вернуться к исходной модели',lambda:self.switch_intelligence(0)))
        self.evolution_info=self.label('Проверьте готовность после оценки модели.'); l.addWidget(self.evolution_info)
        l.addWidget(self.btn('Проверить готовность к большему профилю',self.evolution_check))
    def settings_page(self,l):
        c=self.cfg(); f=QFormLayout()
        self.device=QComboBox()
        for title,key in [('Автоматически (рекомендуется)','auto'),('Процессор','cpu'),('Видеокарта NVIDIA (CUDA)','cuda')]:self.device.addItem(title,key)
        self.device.setCurrentIndex(max(0,self.device.findData(c.get('device','auto')))); f.addRow('На чём работает ИИ',self.device)
        self.web=QComboBox()
        for title,key in [('Без интернета','offline'),('По необходимости','auto'),('Всегда искать в интернете','online')]:self.web.addItem(title,key)
        self.web.setCurrentIndex(max(0,self.web.findData(c.get('web_mode','auto')))); f.addRow('Поиск ответов',self.web)
        self.browser_visible=QCheckBox("Показывать окно Edge при поиске"); self.browser_visible.setChecked(c.get("browser_visible",False)); f.addRow(self.browser_visible)
        self.approved_hosts=QLineEdit(c.get("approved_hosts","")); f.addRow("Разрешённые домены через запятую",self.approved_hosts)
        f.addRow(self.label("Указывайте только сайты, где разрешены автоматическая загрузка и обучение на материалах. Остальные сайты не скачиваются автоматически.","muted"))
        self.ollama=QLineEdit(c.get('ollama_model','')); self.ollama.setPlaceholderText('Необязательно — оставьте пустым'); f.addRow('Дополнительная модель Ollama',self.ollama); l.addLayout(f)
        l.addWidget(self.label('Улучшения обучения','heading')); self.advanced_checks={}
        for k,title,desc in [
            ('native_lora','LoRA для самообучения','Обучает адаптеры существующей модели с контролем качества.'),
            ('native_replay','Повторение знаний','Добавляет подтверждённые примеры только в обучающую выборку.'),
            ('native_int4','INT4 на CPU','Экспериментальное сжатие весов при генерации.'),
            ('native_int8','INT8 на CPU','Экспериментальное квантование; INT4 имеет приоритет.'),
            ('adaptive_batch','Автоматический подбор размера пакета','Подбирает объём данных за один шаг на совместимой видеокарте, чтобы уменьшить риск нехватки памяти.'),
            ('adaptive_lr','Автоматическая скорость обучения','Меняет величину обновления весов по мере обучения.'),
            ('early_stopping','Остановка при отсутствии улучшений','Завершает цикл, если ошибка на проверочных данных перестаёт уменьшаться.'),
            ('flash_attention','Ускоренное внимание (Flash Attention)','Использует совместимый ускоритель видеокарты; иначе обычный режим.'),
            ('compile_model','Экспериментальная компиляция модели','Может ускорить обучение, но требует совместимого компилятора. По умолчанию выключена.'),
            ('adaptive_resources','Автоматическая регулировка ресурсов','Уменьшает число потоков при высокой нагрузке на компьютер.')]:
            w=QCheckBox(title); w.setChecked(bool(c.get(k,k not in ('compile_model','native_lora','native_replay','native_int4','native_int8')))); w.setToolTip(desc); l.addWidget(w); l.addWidget(self.label(desc,'muted')); self.advanced_checks[k]=w
        l.addWidget(self.label('Ограничения нагрузки','heading')); self.limits={}
        for k,title,desc,default,maximum in [
            ('training_limit_minutes','Лимит учебного цикла, мин','Мягкая остановка по времени; 0 — без ограничения.',0,1440),
            ('cpu_threads','Потоки процессора','Количество потоков, а не процент загрузки.',max(1,(os.cpu_count() or 1)//2),os.cpu_count() or 1),
            ('gpu_memory_percent','Лимит видеопамяти, %','Доля памяти видеокарты для PyTorch.',70,100),
            ('ram_limit_gb','Лимит оперативной памяти, ГБ','Мягкое ограничение памяти процесса. 0 — без ограничения.',8,1024),
            ('temperature_limit','Предельная температура видеокарты, °C','0 — контроль температуры выключен.',0,90),
            ('gradient_accumulation','Накопление шагов обучения','Позволяет имитировать больший пакет без пропорционального роста памяти.',1,32),
            ('training_duty_percent','Интенсивность обучения, %','При снижении значения добавляются паузы между шагами.',100,100)]:
            w=QSpinBox(); w.setRange(0 if k in ('ram_limit_gb','temperature_limit','training_limit_minutes') else 1,maximum); w.setValue(int(c.get(k,default))); w.setToolTip(desc); l.addWidget(self.label(title)); l.addWidget(w); l.addWidget(self.label(desc,'muted')); self.limits[k]=w
        l.addWidget(self.btn('Сохранить все настройки',self.save_device_settings,True)); l.addStretch()
    def save_device_settings(self):
        if self.busy & {'Чат','Обучение'}:
            QMessageBox.information(self,'Настройки','Сначала дождитесь завершения обучения или ответа.'); return
        self.save_cfg(approved_hosts=self.approved_hosts.text(),browser_visible=self.browser_visible.isChecked(),device=self.device.currentData(),web_mode=self.web.currentData(),ollama_model=self.ollama.text(),**{k:w.isChecked() for k,w in self.advanced_checks.items()},**{k:w.value() for k,w in self.limits.items()})
        os.environ['NEXUS_APPROVED_HOSTS']=self.approved_hosts.text(); os.environ['NEXUS_BROWSER_VISIBLE']='1' if self.browser_visible.isChecked() else '0'
        self.model=None; self.status.setText('● Настройки сохранены')
    def stop_voice(self):
        self.voice_capture.clear(); self.voice_session=False; self.loop.setChecked(False); self.voice_stop.set(); self.speech_stop.set(); self.voice_info.setText('Голосовой диалог остановлен'); self.chat_voice_status.setText('Голосовой диалог остановлен')
        if not (self.busy & {"Чат","Микрофон"}):self.close_voice_source()
    def load_voices(self):
        def run():
            import pyttsx3
            e=pyttsx3.init(); out=[(v.name,v.id) for v in e.getProperty('voices')]; e.stop(); return out
        self.work('Голоса',run)
    def intelligence_page(self,l):
        l.addWidget(self.label('Управление памятью и знаниями','heading')); self.memory_list=QListWidget(); l.addWidget(self.memory_list)
        l.addWidget(self.btn('Обновить память',self.refresh_memory)); l.addWidget(self.btn('Удалить выбранную запись',self.delete_memory)); l.addWidget(self.btn('Карта источников',self.show_map)); self.map_view=QPlainTextEdit(); self.map_view.setReadOnly(True); l.addWidget(self.map_view); self.refresh_memory()
    def refresh_memory(self):
        from .intelligence import memories
        self.memory_rows=memories(self.store); self.memory_list.clear()
        for _,body in self.memory_rows:self.memory_list.addItem(body[:500])
    def delete_memory(self):
        from .intelligence import forget
        i=self.memory_list.currentRow()
        if i>=0 and QMessageBox.question(self,'Память','Удалить выбранную запись?')==QMessageBox.StandardButton.Yes:
            forget(self.store,self.memory_rows[i][0]); self.refresh_memory()
    def show_map(self):
        from .intelligence import knowledge_map
        self.map_view.setPlainText('\n'.join(f'{source}: {count} фрагментов' for source,count in knowledge_map(self.store)))
    def calc_tool(self):
        from .nextgen import calculate
        q,ok=QInputDialog.getText(self,'Калькулятор','Выражение')
        if ok and q:self.work('Инструмент',lambda:calculate(q))
    def vision_tool(self):
        if self.busy or self.auto['enabled']:return
        from .nextgen import local_chat
        p,_=QFileDialog.getOpenFileName(self,'Изображение','','Изображения (*.png *.jpg *.jpeg *.webp)')
        if not p:return
        m,ok=QInputDialog.getText(self,'Vision','Имя установленной мультимодальной модели Ollama')
        if ok and m:
            self.model=None; self.tokenizer=None
            self.work('Инструмент',lambda:local_chat(m,'Опиши изображение по-русски.',p))
    def tabs(self,l,sections):
        tabs=QTabWidget(); tabs.setUsesScrollButtons(True); tabs.setDocumentMode(True); l.addWidget(tabs,1)
        for title,fn in sections:
            page=QWidget(); layout=QVBoxLayout(page); layout.setContentsMargins(6,10,6,6); layout.setSpacing(10); fn(layout)
            if title=='Диалог':tabs.addTab(page,title)
            else:
                scroll=QScrollArea(); scroll.setWidgetResizable(True); scroll.setWidget(page); tabs.addTab(scroll,title)
        return tabs
    def action_grid(self,l,items):
        items=list(items); grid=QGridLayout(); grid.setSpacing(8); grid.setColumnStretch(0,1); grid.setColumnStretch(1,1)
        for (title,fn),(row,col,span) in zip(items,action_positions([title for title,_ in items])):
            grid.addWidget(self.btn(title,fn),row,col,1,span)
        l.addLayout(grid)
    def action_group(self,l,title,items):
        group=QGroupBox(title); layout=QVBoxLayout(group); self.action_grid(layout,items); l.addWidget(group)
    def actions(self,l,items):
        self.action_grid(l,items); l.addStretch()
    def chat_section(self,l):
        self.chat_tabs=self.tabs(l,[('Диалог',self.chat_page),('История',self.history_page),('Разработка',self.developer_page),('Инструменты',lambda x:self.actions(x,[('Калькулятор',self.calc_tool),('Изображение: выбрать модель Ollama',self.vision_tool)]))]); self.chat_tabs.currentChanged.connect(lambda i:self.refresh_history() if i==1 else None)
    def developer_page(self,l):
        l.addWidget(self.label('Создавайте отдельные проекты через локальную Ollama. Сгенерированный код не запускается автоматически.','muted'))
        self.dev_task=QPlainTextEdit(); self.dev_task.setPlaceholderText('Техническое задание: язык, функции, интерфейс, ограничения'); self.dev_task.setMinimumHeight(105); l.addWidget(self.dev_task)
        l.addWidget(self.btn('Разработать проект',self.develop_project,True))
        self.action_group(l,'Проекты',[('План и критическая проверка',self.cognitive_plan),('Открыть папку проектов',lambda:self.open_dir(APP_HOME/'projects')),('Импортировать и доработать проект',self.revise_project)])
        self.action_group(l,'Проверка кода',[('Проверить синтаксис',self.inspect_project),('Изолированная проверка (Docker)',self.isolated_project_check),('Автоисправление с проверкой (Docker)',self.repair_project)])
        self.action_group(l,'Оценка возможностей учителя',[('Экзамен программирования (Docker)',self.programming_exam),('Универсальный экзамен учителя',self.universal_exam),('План развития универсальных навыков',self.universal_study_report)])
        l.addStretch()
    def universal_exam(self):
        if self.busy:return
        from .universal_exam import run_exam
        preferred=self.cfg().get('local_teacher_model','')
        self.work('Инструмент',lambda:run_exam(APP_HOME/'engineering_memory',preferred))
    def programming_exam(self):
        if self.busy:return
        from .programming_exam import run_exam
        if QMessageBox.question(self,'Экзамен','Запустить шесть заданий Ollama и проверку в Docker без сети? Требуется образ python:3.12-slim.')!=QMessageBox.StandardButton.Yes:return
        preferred=self.cfg().get('local_teacher_model','')
        self.work('Инструмент',lambda:run_exam(APP_HOME/'engineering_memory',preferred))
    def cognitive_plan(self):
        if self.busy:return
        from .cognitive import plan_task
        task=self.dev_task.toPlainText(); preferred=self.cfg().get('ollama_model','')
        self.work('Инструмент',lambda:plan_task(task,preferred))
    def repair_project(self):
        if self.busy:return
        from .self_correct import repair_project
        from .engineering import PROFILES
        source=QFileDialog.getExistingDirectory(self,'Выберите проект для исправления')
        if not source:return
        profile,ok=QInputDialog.getItem(self,'Профиль','Язык',list(PROFILES),0,False)
        if not ok:return
        if QMessageBox.question(self,'Автоисправление','Передать исходники и диагностику локальной модели и выполнить до двух повторных проверок в Docker без сети? Удалите секреты. Оригинал не изменяется.')!=QMessageBox.StandardButton.Yes:return
        task=self.dev_task.toPlainText(); preferred=self.cfg().get('ollama_model','')
        self.work('Инструмент',lambda:repair_project(APP_HOME/'projects',source,profile,task,preferred))
    def isolated_project_check(self):
        if self.busy:return
        from .engineering import check_project, PROFILES
        source=QFileDialog.getExistingDirectory(self,'Выберите проект для проверки')
        if not source:return
        profile,ok=QInputDialog.getItem(self,'Профиль','Язык',list(PROFILES),0,False)
        if not ok:return
        if QMessageBox.question(self,'Изолированная проверка','Запустить проверку копии проекта в Docker без сети? Требуется заранее установленный образ. Docker не является абсолютной защитой.')!=QMessageBox.StandardButton.Yes:return
        self.work('Инструмент',lambda:check_project(source,profile))
    def develop_project(self):
        if self.busy:return
        from .developer_studio import develop
        task=self.dev_task.toPlainText(); preferred=self.cfg().get('ollama_model','')
        self.work('Инструмент',lambda:develop(APP_HOME/'projects',task,preferred))
    def revise_project(self):
        if self.busy:return
        from .developer_studio import revise
        source=QFileDialog.getExistingDirectory(self,'Выберите исходный проект')
        if not source:return
        if QMessageBox.question(self,'Импорт','Текст исходников будет передан локальной модели Ollama. Проверьте отсутствие секретов. Оригинал не изменяется.')!=QMessageBox.StandardButton.Yes:return
        task=self.dev_task.toPlainText(); preferred=self.cfg().get('ollama_model','')
        self.work('Инструмент',lambda:revise(APP_HOME/'projects',source,task,preferred))
    def inspect_project(self):
        if self.busy:return
        from .developer_studio import import_sources,validate
        source=QFileDialog.getExistingDirectory(self,'Выберите проект')
        if not source:return
        def check():
            files,errors=validate(import_sources(source))
            return f'Файлов: {len(files)}\n'+('\n'.join(errors) if errors else 'Ошибок синтаксиса Python/JSON не обнаружено.')+'\nКод не исполнялся.'
        self.work('Инструмент',check)
    def knowledge_section(self,l):
        self.tabs(l,[('Материалы',self.knowledge_page),('Память',self.intelligence_page),('Импорт и экспорт',lambda x:self.actions(x,[('Импорт веб-страницы',self.import_web),('Добавить обучающий диалог',self.add_dialogue),('Hugging Face: поиск датасетов',self.find_datasets),('Hugging Face: конфигурации и разделы',self.hf_splits),('Hugging Face: загрузить диалоги',self.hf_download),('Остановить загрузку',lambda:self.collect_stop.set()),('Экспорт обучающих данных',self.export_data),('Проверить и очистить датасет (отчёт)',self.audit_dataset),('Открыть хранилище',lambda:self.open_dir(APP_HOME))]))])
    def train_section(self,l):
        self.train_page(l); l.addWidget(self.label('Диалоги и история обучения','heading')); self.actions(l,[('Обучить на диалогах (SFT)',self.train_sft),('Проверить корпус диалогов',self.audit_sft),('История ошибки обучения',self.loss_history)])
    def auto_section(self,l):
        self.tabs(l,[('Цикл обучения',self.auto_page),('Учителя Ollama',self.teacher_page),('Центр развития',self.evolution_page),('Поисковики',self.search_page),('Учебные материалы',self.external_teacher_page),('Исследования',self.research_review_page)])
    def research_review_page(self,l):
        from .cognitive_memory import review_rows, approve
        from .research_journal import recent
        self.research_view=QTextBrowser(); l.addWidget(self.research_view,1)
        def refresh():
            rows=review_rows(APP_HOME)
            self.research_view.setPlainText('Исследования (не проверены):\n'+'\n'.join(str(r) for r in recent(APP_HOME))+'\n\nОценки источников:\n'+'\n\n'.join(str(r) for r in rows))
        def accept():
            n,ok=QInputDialog.getInt(self,'Подтверждение','ID проверенной вами записи',1,1,2147483647)
            if ok:
                try: approve(APP_HOME,n); refresh()
                except Exception as e: QMessageBox.warning(self,'Проверка',str(e))
        l.addWidget(self.btn('Обновить журнал',refresh)); l.addWidget(self.btn('Подтвердить запись по ID',accept)); refresh()
    def evolution_page(self,l):
        l.addWidget(self.label('Центр развития NEXUS','heading'))
        l.addWidget(self.label('Ученик составляет план, спрашивает учителей, сравнивает ответы и передаёт их отдельному рецензенту. Только вы допускаете примеры к обучению.','muted'))
        self.ev_state=self.label('Готов к учебному сеансу','activity'); l.addWidget(self.ev_state)
        self.ev_progress=QProgressBar(); self.ev_progress.setRange(0,1); self.ev_progress.setValue(0); l.addWidget(self.ev_progress)
        self.ev_topic=QLineEdit(); self.ev_topic.setPlaceholderText('Например: программирование на Python'); l.addWidget(self.ev_topic)
        self.ev_advanced=QCheckBox('Настроить роли и расписание вручную'); l.addWidget(self.ev_advanced)
        details=QWidget(); form=QFormLayout(details)
        self.ev_student=QComboBox(); self.ev_teachers=QComboBox(); self.ev_reviewer=QComboBox()
        for combo in (self.ev_student,self.ev_teachers,self.ev_reviewer):
            combo.setEditable(True); combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.ev_rounds=QSpinBox(); self.ev_rounds.setRange(1,5); self.ev_rounds.setValue(3)
        self.ev_minutes=QSpinBox(); self.ev_minutes.setRange(1,60); self.ev_minutes.setValue(20)
        self.ev_repeat=QSpinBox(); self.ev_repeat.setRange(1,5); self.ev_repeat.setValue(1)
        self.ev_interval=QSpinBox(); self.ev_interval.setRange(1,120); self.ev_interval.setValue(15)
        self.ev_schedule=None; self.ev_due=0; self.ev_active=False
        for label,w in [('Ученик',self.ev_student),('Учителя (через запятую)',self.ev_teachers),('Рецензент',self.ev_reviewer),('Раунды',self.ev_rounds),('Лимит, мин',self.ev_minutes),('Число сеансов',self.ev_repeat),('Пауза, мин',self.ev_interval)]:form.addRow(label,w)
        self.ev_practice=QCheckBox('Самопроверка без независимой оценки'); form.addRow(self.ev_practice)
        l.addWidget(details); details.hide(); self.ev_advanced.toggled.connect(details.setVisible)
        self.ev_roles=self.label('Сначала подберите установленные модели.','muted'); l.addWidget(self.ev_roles)
        self.action_grid(l,[('Подобрать модели автоматически',self.ev_autopick),('Список установленных моделей',self.ev_models)])
        buttons=QHBoxLayout(); buttons.addWidget(self.btn('Начать учебный сеанс',self.ev_start,True)); buttons.addWidget(self.btn('Остановить',self.ev_stop)); l.addLayout(buttons)
        self.ev_log=QPlainTextEdit(); self.ev_log.setReadOnly(True); self.ev_log.setMinimumHeight(130); self.ev_log.document().setMaximumBlockCount(300); l.addWidget(self.ev_log)
        self.tabs(l,[('Материалы',lambda x:self.actions(x,[('Проверить и принять диалоги',self.ev_review),('Отклонить диалоги',lambda:self.ev_review(True)),('История сеансов',self.ev_history),('Статистика сеансов',self.ev_stats),('Экспорт датасета LoRA',self.ev_adapter_export)])),('Развитие программы',lambda x:self.actions(x,[('Аудит исходного проекта',self.ev_audit),('Предложить изменение модуля',self.ev_propose),('Открыть предложения',lambda:self.open_dir(APP_HOME/'self_proposals')),('Сравнить кандидат в Docker',self.ev_compare),('Подготовить отдельную сборку',self.ev_prepare_release),('Собрать проверенного кандидата',self.ev_build_release),('Сохранить доверенный установщик',self.archive_installer),('Проверить архив версий',self.release_inventory),('Открыть архив версий',lambda:self.open_dir(APP_HOME/'release_archive'))]))])
    def ev_ready(self):
        if self.busy or self.auto['enabled'] or self.ev_schedule:
            QMessageBox.information(self,'Центр развития','Остановите другие операции и автоматическое обучение.');return False
        return True
    def ev_models(self):
        if not self.ev_ready():return
        from .local_teacher import installed
        self.work('Список моделей развития',lambda:tuple('ollama/'+n for n in installed()))
    def ev_autopick(self):
        if not self.ev_ready():return
        preferred=self.cfg().get('local_teacher_model','')
        def choose():
            from .ollama_manager import inventory
            from .adaptive_performance import memory_snapshot
            from .evolution_center import suggest_roles
            m=memory_snapshot()
            return suggest_roles(inventory(),m['ram_free'],m['vram_free'],preferred)
        self.work('Подбор учителей',choose)
    def ev_start(self):
        if not self.ev_ready():return
        topic=self.ev_topic.text().strip(); specs=[self.ev_student.currentText().strip(),*[x.strip() for x in self.ev_teachers.currentText().split(',')],self.ev_reviewer.currentText().strip()]
        if not topic or not all('/' in x for x in specs) or not 3<=len(specs)<=5 or (len(set(specs))!=len(specs) and not (self.ev_practice.isChecked() and len(specs)==3 and len(set(specs))==1 and specs[0].startswith('ollama/'))):
            QMessageBox.warning(self,'Центр развития','Введите тему, ученика, 1–3 разных учителей и отдельного рецензента.');return
        external=any(not x.startswith('ollama/') for x in specs)
        if external and QMessageBox.question(self,'Облачные учителя','Тема и сгенерированные вопросы/ответы будут переданы выбранным сервисам. Возможна платная тарификация. Не включайте личные или конфиденциальные данные. Разрешены ли эти запросы и использование ответов?')!=QMessageBox.StandardButton.Yes:return
        practice=len(set(specs))==1
        rounds=self.ev_rounds.value(); minutes=self.ev_minutes.value(); threads=self.cfg().get('cpu_threads',2)
        repeat=self.ev_repeat.value()
        if external and repeat>1:
            QMessageBox.warning(self,'Центр развития','Облачные сеансы запускаются только по одному для контроля расходов.');return
        self.ev_log.clear()
        if repeat>1:self.ev_schedule={'remaining':repeat-1,'interval':self.ev_interval.value()*60,'args':(topic,specs,rounds,minutes,threads,external,practice)}
        self.ev_launch(topic,specs,rounds,minutes,threads,external,practice)
    def ev_stop(self):
        self.ev_schedule=None
        if 'Развитие' in self.busy:self.collect_stop.set()
        self.ev_log.appendPlainText('Расписание остановлено.')
    def ev_launch(self,topic,specs,rounds,minutes,threads,external,practice=False):
        self.ev_active=True; self.ev_state.setText('Подготовка учебного сеанса'); self.ev_progress.setRange(0,0)
        self.collect_stop.clear(); self.model=None; self.tokenizer=None
        def run():
            from .evolution_center import local_agent,run_session
            from .cloud_teachers import agent
            from .local_teacher import request
            from .ollama_manager import inventory
            from .adaptive_performance import memory_snapshot,fits_model
            from .semantic_memory import is_embedding
            from .cancellation import network_call
            local=any(x.startswith('ollama/') for x in specs)
            inv=dict(network_call(inventory,self.collect_stop,40)) if local else {}
            def resource():
                m=memory_snapshot()
                if m['ram_free']<1024**3:raise MemoryError('Недостаточно свободной оперативной памяти')
            agents=[]
            for spec in specs:
                provider,model=spec.split('/',1)
                if provider=='ollama':
                    if model not in inv or is_embedding(model):raise ValueError('Не установлена диалоговая модель: '+model)
                    m=memory_snapshot()
                    if not fits_model(inv[model],m['ram_free'],m['vram_free']):raise MemoryError('Модель не помещается: '+model)
                    base=local_agent(model,request,self.collect_stop,threads)
                    def checked(base=base,model=model):
                        def call(prompt):
                            m=memory_snapshot()
                            if not fits_model(inv[model],m['ram_free'],m['vram_free']):raise MemoryError('Недостаточно памяти: '+model)
                            return base(prompt)
                        return call
                    agents.append((spec,checked()))
                else:agents.append(agent(provider,model,self.collect_stop,consent=external))
            return run_session(APP_HOME,topic,agents[0],agents[1:-1],agents[-1],rounds,self.collect_stop,lambda msg:self.events.result.emit('ev_progress',(True,msg)),resource,minutes,practice=practice)
        self.work('Развитие',run)
    def ev_review(self,reject=False):
        if not self.ev_ready():return
        from .evolution_center import review_files,load_review,approve_review,reject_review
        files=review_files(APP_HOME)
        if not files:self.result_dialog('Очередь','Нет материалов для проверки.');return
        name,ok=QInputDialog.getItem(self,'Очередь проверки','Выберите файл',[p.name for p in files],0,False)
        if not ok:return
        path=APP_HOME/'teacher_review'/name
        try:
            rows,digest=load_review(APP_HOME,path)
            evidence=path.with_suffix('.evidence')
            details='\n\n'.join(q+'\n'+a for q,a in rows)
            if evidence.exists(): details+='\n\nАвтоматическая оценка (не доказательство):\n'+evidence.read_text(encoding='utf-8')[:30000]
            self.result_dialog('Проверьте все ответы',details)
            if reject:
                if QMessageBox.question(self,'Отклонение','Перенести файл в архив отклонённых, не обучая модель?')==QMessageBox.StandardButton.Yes:
                    reject_review(APP_HOME,path,digest,True); self.ev_log.appendPlainText('Диалоги отклонены.')
                return
            if QMessageBox.question(self,'Подтверждение','Все факты проверены, права использования подтверждены? Добавить диалоги в обучающий датасет?')!=QMessageBox.StandardButton.Yes:return
            n=approve_review(APP_HOME,DATA_DIR,path,digest,True)
            self.refresh_files(); self.refresh_library(); self.ev_log.appendPlainText(f'Добавлено: {n}. Запустите SFT отдельно.')
        except (ValueError,OSError) as exc:QMessageBox.warning(self,'Очередь',str(exc))
    def ev_stats(self):
        from .evolution_stats import session_stats
        from .qt_graph import SessionGraph
        dialog=QDialog(self); dialog.setWindowTitle('Статистика учебных сеансов'); dialog.resize(650,360)
        layout=QVBoxLayout(dialog); layout.addWidget(SessionGraph(session_stats(APP_HOME)))
        layout.addWidget(self.label('Оценка рецензента не доказывает истинность ответа. Самопроверки исключены.','muted'))
        dialog.exec()
    def ev_history(self):
        from .evolution_center import history
        self.result_dialog('История развития',history(APP_HOME))
    def ev_audit(self):
        if not self.ev_ready():return
        source=QFileDialog.getExistingDirectory(self,'Выберите папку исходного проекта NEXUS')
        if source:
            from .evolution_center import audit_source
            self.work('Развитие',lambda:audit_source(source))
    def ev_propose(self):
        if not self.ev_ready():return
        model=self.ev_student.currentText().strip()
        if not model.startswith('ollama/'):QMessageBox.warning(self,'Улучшение','Для анализа исходников укажите локального ученика Ollama.');return
        source=QFileDialog.getExistingDirectory(self,'Папка исходного проекта NEXUS')
        if not source:return
        module,ok=QInputDialog.getText(self,'Модуль','Имя модуля Python из nexus/ (например ui_theme.py)')
        if not ok:return
        task,ok=QInputDialog.getMultiLineText(self,'Улучшение','Опишите улучшение. Результат — только предложение и diff.')
        if not ok:return
        from .self_evolution import proposal
        from .local_teacher import request
        self.collect_stop.clear()
        self.work('Развитие',lambda:proposal(APP_HOME,source,module,task,model.split('/',1)[1],request,self.collect_stop))
    def ev_adapter_export(self):
        if not self.ev_ready():return
        path,ok=QFileDialog.getSaveFileName(self,'Экспорт подтверждённого датасета LoRA',str(APP_HOME/'adapter_data.json'),'JSON (*.json)')
        if not path:return
        if QMessageBox.question(self,'Проверка материалов','Права использования и проверка учительских диалогов подтверждены? Экспортируются только принятые материалы.')!=QMessageBox.StandardButton.Yes:return
        from .adapter_data import export_reviewed
        self.work('Развитие',lambda:export_reviewed(DATA_DIR,path,True))
    def ev_compare(self):
        if not self.ev_ready():return
        source=QFileDialog.getExistingDirectory(self,'Выберите исходный проект NEXUS')
        if not source:return
        folder=QFileDialog.getExistingDirectory(self,'Выберите папку предложения',str(APP_HOME/'self_proposals'))
        if not folder:return
        test,_=QFileDialog.getOpenFileName(self,'Выберите доверенный автономный unittest для одного модуля','','Python (*.py)')
        if not test:return
        if QMessageBox.question(self,'Изолированное сравнение','Запустить выбранный вами тест для оригинала и кандидата в Docker без сети? Требуются заранее установленный Docker и образ python:3.12-slim. Код на хосте не запускается. Исходники не изменяются.')!=QMessageBox.StandardButton.Yes:return
        from .candidate_checks import compare
        self.work('Развитие',lambda:compare(source,folder,test,True))
    def ev_prepare_release(self):
        if not self.ev_ready():return
        source=QFileDialog.getExistingDirectory(self,'Исходный проект NEXUS')
        if not source:return
        folder=QFileDialog.getExistingDirectory(self,'Проверенное предложение',str(APP_HOME/'self_proposals'))
        if not folder:return
        dest=QFileDialog.getExistingDirectory(self,'Отдельная папка для кандидата')
        if not dest:return
        if QMessageBox.question(self,'Подготовка','Создать отдельную копию исходников? Код не запускается. Перед сборкой вручную проверьте изменения.')!=QMessageBox.StandardButton.Yes:return
        from .candidate_release import prepare
        self.work('Развитие',lambda:'Кандидат подготовлен: '+str(prepare(source,folder,dest,True))+' — проверьте код перед BUILD_ALL.bat')
    def ev_build_release(self):
        if not self.ev_ready():return
        root=QFileDialog.getExistingDirectory(self,'Подготовленная папка кандидата')
        if not root:return
        if QMessageBox.question(self,'Сборка кандидата','Вы проверили весь код и доверяете ему? Сборка запускает код локально с вашими правами, не в Docker. Установщик не будет запущен автоматически.')!=QMessageBox.StandardButton.Yes:return
        from .candidate_build import build
        self.work('Развитие',lambda:'Установщик кандидата: '+str(build(root,True)))
    def archive_installer(self):
        path,_=QFileDialog.getOpenFileName(self,'Выберите доверенный установщик','','EXE (*.exe)')
        if not path:return
        from .release_archive import archive
        self.work('Инструмент',lambda:str(archive(APP_HOME,path)))
    def release_inventory(self):
        from .release_archive import inventory
        self.work('Инструмент',lambda:inventory(APP_HOME))
    def teacher_page(self,l):
        l.addWidget(self.label('Локальные учителя','heading'))
        l.addWidget(self.label('1. Установите Ollama. 2. Скачайте модель. 3. Создайте и проверьте учебные диалоги.','muted'))
        self.teacher_status=self.label(('Очередь на паузе: '+self.downloads.failure+' • Продолжить загрузки') if self.downloads.failure else ('Выбранный учитель (установка не проверена): '+self.cfg().get('local_teacher_model','qwen2.5:1.5b')),'activity'); l.addWidget(self.teacher_status)
        self.teacher_progress=QProgressBar(); self.teacher_progress.setRange(0,100); self.teacher_progress.setValue(0); l.addWidget(self.teacher_progress)
        self.action_group(l,'Скачивание и установка моделей',[('Скачать модель учителя',self.local_teacher_pull),('Очередь загрузок',self.download_queue_report),('Приостановить загрузку',self.pause_downloads),('Продолжить загрузки',self.resume_downloads),('Очистить очередь загрузок',self.clear_download_queue)])
        self.action_group(l,'Учебные материалы',[('Выбрать установленную модель',self.local_teacher_select),('Создать учебные диалоги',self.local_teacher_generate),('Остановить создание диалогов',lambda:self.collect_stop.set()),('Открыть папку примеров учителя',lambda:self.open_dir(APP_HOME/'teacher_review'))])
        self.action_group(l,'Управление Ollama',[('Управление моделями и удаление',self.ollama_manage),('Выгрузить учителя из памяти',self.local_teacher_unload),('Диагностика Ollama',self.system_health),('Установить Ollama через Winget',self.install_ollama),('Скачать установщик Ollama (сайт)',lambda:QDesktopServices.openUrl(QUrl('https://ollama.com/download/windows'))),('Удалить приложение Ollama',self.ollama_uninstall)])
        l.addStretch()
    def external_teacher_page(self,l):
        from .manual_import_ui import DropZone
        l.addWidget(self.label('Учебные материалы из любого источника','heading'))
        l.addWidget(self.label('Подготовьте запрос для любого ИИ, проверьте ответы и импортируйте JSON или JSONL.','muted'))
        l.addWidget(self.btn('Скопировать учебный запрос',self.manual_prompt,True))
        l.addWidget(self.btn('Вставить JSON из текста',self.manual_import))
        l.addWidget(DropZone(self.import_json_dialogues))
        l.addWidget(self.btn('Выбрать файлы JSON / JSONL',self.import_json_dialogues))
        l.addWidget(self.btn('Открыть папку ручных примеров',lambda:self.open_dir(DATA_DIR/'manual_examples')))
        self.action_group(l,'Дополнительные интеграции',[('Яндекс: проверка подключения',self.yandex_check),('Алиса: проверка подключения',self.alice_check),('Алиса: диагностика автоматического запроса',self.alice_auto)])
        l.addStretch()
    def search_page(self,l):
        from .russian_search import status
        l.addWidget(self.label('Интернет-поиск','heading'))
        l.addWidget(self.label('Все настроенные поисковики участвуют в каждом цикле поиска, если не действует пауза. Включите интернет-поиск в настройках самообучения.','muted'))
        for title,ready in status():
            card=QGroupBox(title); layout=QVBoxLayout(card)
            layout.addWidget(self.label('Настроен • доступность проверяется при запросе' if ready else 'Нужен API-ключ','muted')); l.addWidget(card)
        l.addWidget(self.label('Google через Edge не требует ключа. SearXNG: JARVIS_SEARXNG_URL. Google и Bing API: NEXUS_SERPAPI_KEY. Brave: NEXUS_BRAVE_API_KEY. Яндекс API: NEXUS_YANDEX_API_KEY и NEXUS_YANDEX_FOLDER_ID. После установки переменных Windows перезапустите NEXUS.'))
        l.addWidget(self.btn('История интернет-поиска',self.internet_history)); l.addStretch()
    def model_section(self,l):
        self.model_page(l); l.addWidget(self.btn("Управление хранилищем моделей",self.storage_dialog)); self.actions(l,[('Оценить ответы модели',self.evaluate_model),('Расширенная оценка (100)',lambda:self.evaluate_model(True)),('Смысловая оценка (Ollama)',self.semantic_evaluation),('История смысловой оценки',self.semantic_history),('История оценки модели',self.evaluation_history),('Резервная копия весов уровня',self.evaluation_backup),('Резервная копия всех данных',self.backup_now),('График качества ответов',self.quality_progress)])
        self.tool_out=QPlainTextEdit(); self.tool_out.setReadOnly(True); self.tool_out.setMinimumHeight(140); l.addWidget(self.tool_out)
    def storage_dialog(self):
        if self.busy or self.auto['enabled']:
            QMessageBox.information(self,'Хранилище','Остановите самообучение и дождитесь завершения задач.'); return
        from .storage_manager import inventory,delete_level,cleanup,cleanup_plan,retention_settings
        d=QDialog(self); d.setWindowTitle('Хранилище моделей'); d.resize(580,420); l=QVBoxLayout(d)
        l.addWidget(self.label('Модели и место на диске','heading'))
        l.addWidget(self.label('База знаний общая. Удаление уровня необратимо. Активная модель защищена.','muted'))
        choices=QComboBox(); l.addWidget(choices)
        info=QPlainTextEdit(); info.setReadOnly(True); l.addWidget(info)
        active=self.cfg().get('intelligence_level',0)
        def refresh():
            choices.clear(); lines=[]
            for r in inventory(CKPT_DIR):
                n=r['level']; title='Исходная' if n==0 else f'Уровень {n}'
                lines.append(f"{title}: {r['bytes']/2**20:.1f} МБ | копий: {r['backups']}"+(' | активная' if n==active else ''))
                if n!=active and r['bytes']:choices.addItem(title,n)
            info.setPlainText('\n'.join(lines))
        def remove():
            n=choices.currentData()
            if n is None:return
            if QMessageBox.question(d,'Удаление','Навсегда удалить выбранные веса, словарь, кандидатов и копии?')!=QMessageBox.StandardButton.Yes:return
            try:
                count,size=delete_level(CKPT_DIR,n,active); refresh(); QMessageBox.information(d,'Хранилище',f'Удалено {count} файлов, освобождено {size/2**20:.1f} МБ')
            except Exception as e: QMessageBox.warning(d,'Хранилище',str(e))
        def clean():
            try:
                targets=cleanup_plan(CKPT_DIR,keep.value(),days.value()); size=sum(f.stat().st_size for f in targets)
                if not targets: QMessageBox.information(d,'Хранилище','Нет устаревших файлов'); return
                if QMessageBox.question(d,'Очистка',f'Удалить {len(targets)} файлов ({size/2**20:.1f} МБ)?')!=QMessageBox.StandardButton.Yes:return
                count,size=cleanup(CKPT_DIR,keep.value(),days.value()); refresh(); QMessageBox.information(d,'Хранилище',f'Удалено {count} файлов, освобождено {size/2**20:.1f} МБ')
            except Exception as e: QMessageBox.warning(d,'Хранилище',str(e))
        keep=QSpinBox(); keep.setRange(1,100); days=QSpinBox(); days.setRange(1,365)
        k,c=retention_settings(self.cfg()); keep.setValue(k); days.setValue(c)
        form=QFormLayout(); form.addRow('Хранить датированных копий на уровень',keep); form.addRow('Срок кеша (дней)',days); l.addLayout(form)
        keep.valueChanged.connect(lambda v:self.save_cfg(storage_keep=v)); days.valueChanged.connect(lambda v:self.save_cfg(storage_cache_days=v))
        auto=QCheckBox('Автоматически удалять старые точки сохранения и кеш'); auto.setChecked(self.cfg().get('storage_auto',True)); auto.toggled.connect(lambda v:self.save_cfg(storage_auto=v)); l.addWidget(auto)
        l.addWidget(self.label('latest.pt, previous.pt и незавершённое обучение защищены. Проверка при простое не чаще одного раза в 15 минут.','muted'))
        l.addWidget(self.btn('Удалить выбранную модель',remove)); l.addWidget(self.btn('Очистить старые копии и кеш',clean)); refresh()
        self.storage_dialog_open=True
        try:d.exec()
        finally:self.storage_dialog_open=False; self.next_storage_cleanup=0
    def storage_auto_cleanup(self):
        if self.closing or self.busy or self.storage_dialog_open or time.monotonic()<self.next_storage_cleanup:return
        self.next_storage_cleanup=time.monotonic()+900
        if not self.cfg().get('storage_auto',True):return
        try:
            from .storage_manager import cleanup,retention_settings
            count,size=cleanup(CKPT_DIR,*retention_settings(self.cfg()))
            if count:self.log.appendPlainText(f'Автоочистка: {count} файлов, {size/2**20:.1f} МБ')
            limit=self.cfg().get('storage_limit_gb',0)
            if type(limit) is int and 0<limit<=10000:
                from .guardrails import budget_cleanup
                n,b,excess=budget_cleanup(CKPT_DIR,limit*2**30)
                if n or excess:self.log.appendPlainText(f'Лимит моделей: удалено {n}, освобождено {b/2**20:.1f} МБ; превышение {excess/2**20:.1f} МБ')
        except Exception as e:self.log.appendPlainText('Автоочистка: '+str(e))
    def monitor_section(self,l):
        self.tabs(l,[('Нагрузка',self.monitor_page),('Ускорение',self.hardware_page),('Обслуживание',self.maintenance_page)])
    def maintenance_page(self,l):
        for key,title in [('extended_quality_gate','Расширенная проверка качества (100 вопросов, медленнее)'),('smart_router','Умный выбор маршрута ответа'),('daily_backup','Ежедневная резервная копия при простое'),('prune_full_backups','Удалять старые проверенные полные копии (оставлять 3)')]:
            w=QCheckBox(title); w.setChecked(bool(self.cfg().get(key,False))); w.toggled.connect(lambda v,k=key:self.save_cfg(**{k:v})); l.addWidget(w)
        limit=QSpinBox(); limit.setRange(0,10000); limit.setSuffix(' ГБ'); limit.setSpecialValueText('Без лимита'); limit.setValue(self.cfg().get('storage_limit_gb',0)); limit.valueChanged.connect(lambda v:self.save_cfg(storage_limit_gb=v)); l.addWidget(self.label('Мягкий лимит файлов моделей (при автоочистке)')); l.addWidget(limit)
        l.addWidget(self.btn('Эффективность самообучения',self.learning_efficiency))
        l.addWidget(self.btn('Совместимость моделей Ollama',self.model_compatibility))
        l.addWidget(self.btn('Диагностика данных и хранилища',self.run_maintenance_check))
        l.addWidget(self.btn('Активные задачи',lambda:self.result_dialog('Задачи',('\n'.join(sorted(self.busy)) or 'Нет активных задач')+'\n\n'+self.downloads.summary())))
        l.addWidget(self.label('Автокопирование выключено по умолчанию. Копии данных могут занимать значительное место.','muted'))
    def learning_efficiency(self):
        from .optimization import efficiency_report
        self.result_dialog('Эффективность самообучения',efficiency_report(self.model_folder()))
    def model_compatibility(self):
        from .optimization import compatibility_report
        self.work('Инструмент',compatibility_report)
    def quality_progress(self):
        from .guardrails import history_text
        from .guardrails import history
        from .qt_graph import QualityGraph
        d=QDialog(self); d.setWindowTitle('История качества'); d.resize(760,560)
        l=QVBoxLayout(d); l.addWidget(QualityGraph(history(self.model_folder())))
        t=QPlainTextEdit(); t.setReadOnly(True); t.setPlainText(history_text(self.model_folder())); l.addWidget(t); d.exec()
    def run_maintenance_check(self):
        from .stability import diagnostics
        self.work('Инструмент',lambda:diagnostics(APP_HOME))
    def settings_section(self,l):
        self.settings_tabs=self.tabs(l,[('Интерфейс',self.appearance_page),('Общие',self.settings_page),('Голос',self.voice_page)])
    def context_help(self):
        section=next((name for name,page in self.pages.items() if page is self.stack.currentWidget()),'Помощь')
        d=QDialog(self); d.setWindowTitle('Справка — '+section); d.resize(760,600)
        layout=QVBoxLayout(d); browser=QTextBrowser(); browser.setMarkdown(help_text(section)); layout.addWidget(browser)
        layout.addWidget(self.btn('Закрыть',d.accept)); d.exec()
    def help_page(self,l):
        l.addWidget(self.label('Руководство и справка','heading'))
        self.help_search=QLineEdit(); self.help_search.setPlaceholderText('Поиск по справке…'); l.addWidget(self.help_search)
        self.help_sections=QComboBox(); self.help_sections.addItems(list(GUIDE)); l.addWidget(self.help_sections)
        self.help_browser=QTextBrowser(); self.help_browser.setMinimumHeight(420); l.addWidget(self.help_browser,1)
        self.help_sections.currentTextChanged.connect(self.update_help)
        self.help_search.textChanged.connect(self.update_help)
        self.update_help()
    def update_help(self,*args):
        query=self.help_search.text().strip().casefold()
        if query:
            matches=[text for text in GUIDE.values() if query in text.casefold()]
            self.help_browser.setMarkdown('\n\n---\n\n'.join(matches) or 'Ничего не найдено. Попробуйте другое слово.')
        else:
            self.help_browser.setMarkdown(help_text(self.help_sections.currentText()))
    def appearance_page(self,l):
        l.addWidget(self.label('Оформление','heading')); theme=QComboBox()
        theme.addItem('Графитовая','dark'); theme.addItem('Светлая','light')
        theme.setCurrentIndex(1 if self.cfg().get('ui_theme')=='light' else 0)
        theme.currentIndexChanged.connect(lambda _:self.apply_theme(theme.currentData()))
        l.addWidget(theme); l.addWidget(self.label('Тема сохраняется автоматически. Веса модели не изменяются.','muted')); l.addStretch()
    def result_dialog(self,title,value):
        d=QDialog(self); d.setWindowTitle(title); d.resize(760,480); l=QVBoxLayout(d); t=QPlainTextEdit(str(value)); t.setReadOnly(True); l.addWidget(t); d.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose); d.show()
    def open_dir(self,p):
        p.mkdir(exist_ok=True,parents=True); QDesktopServices.openUrl(QUrl.fromLocalFile(str(p)))
    def evaluate_model(self,extended=False):
        if self.busy or self.auto['enabled']:
            QMessageBox.information(self,'Оценка','Остановите самообучение и дождитесь завершения операций.'); return
        from .evaluation_engine import inspect
        folder=self.model_folder(); cfg=self.cfg(); self.model=None; self.tokenizer=None; self.stop.clear()
        self.work('Оценка',lambda:inspect(folder,cfg,self.stop,extended))
    def semantic_evaluation(self):
        if self.busy or self.auto['enabled']:
            QMessageBox.information(self,'Оценка','Остановите самообучение и дождитесь завершения операций.'); return
        from .semantic_evaluation import inspect
        folder=self.model_folder(); cfg=self.cfg(); self.model=None; self.tokenizer=None; self.stop.clear()
        self.work('Оценка',lambda:inspect(folder,cfg,self.stop))
    def semantic_history(self):
        p=self.model_folder()/'evaluation_semantic.jsonl'
        self.result_dialog('История смысловой оценки',p.read_text(encoding='utf-8') if p.exists() else 'История пока пуста')
    def evaluation_history(self):
        p=self.model_folder()/'evaluation.jsonl'
        self.tool_out.setPlainText(p.read_text(encoding='utf-8') if p.exists() else 'История оценки пока пуста')
    def evaluation_backup(self):
        if self.busy or self.auto['enabled']: return
        from .evaluation_engine import backup_checkpoint
        folder=self.model_folder(); self.work('Инструмент',lambda:str(backup_checkpoint(folder)))
    def backup_now(self):
        if self.busy:return
        from .adaptive import backup
        self.work('Инструмент',lambda:str(backup(APP_HOME)))
    def loss_history(self):
        p=APP_HOME/'learning_history.jsonl'; self.result_dialog('История обучения',p.read_text(encoding='utf-8') if p.exists() else 'История пока пуста')
    def find_datasets(self):
        if self.busy or self.auto['enabled']:return
        from .hf_datasets import search
        topic,ok=QInputDialog.getText(self,'Hugging Face','Тема или название датасета')
        if ok and topic.strip():
            self.collect_stop.clear(); self.work('Инструмент',lambda:search(topic,self.collect_stop))
    def hf_splits(self):
        if self.busy or self.auto['enabled']:return
        from .hf_datasets import splits
        name,ok=QInputDialog.getText(self,'Hugging Face','ID датасета (автор/название)')
        if ok and name.strip():
            self.collect_stop.clear(); self.work('Инструмент',lambda:splits(name.strip(),self.collect_stop))
    def hf_download(self):
        if self.busy or self.auto['enabled']:return
        from .hf_datasets import download
        name,ok=QInputDialog.getText(self,'Hugging Face','ID датасета (автор/название)')
        if not ok or not name.strip():return
        config,ok=QInputDialog.getText(self,'Hugging Face','Конфигурация',text='default')
        if not ok:return
        split,ok=QInputDialog.getText(self,'Hugging Face','Раздел',text='train')
        if not ok:return
        offset,ok=QInputDialog.getInt(self,'Hugging Face','Начальная строка',0,0,2147483647)
        if not ok:return
        count,ok=QInputDialog.getInt(self,'Hugging Face','Количество строк за загрузку',500,1,100000)
        if not ok:return
        self.collect_stop.clear()
        self.work('Импорт',lambda:download(DATA_DIR,name.strip(),config.strip(),split.strip(),offset,count,self.collect_stop,self.auto_messages.put))
    def yandex_check(self):
        if self.busy or self.auto['enabled']:
            QMessageBox.information(self,'Проверка','Сначала остановите самообучение и дождитесь завершения задач.'); return
        from .browser_engine import search
        self.collect_stop.clear()
        self.work('Инструмент',lambda:'Яндекс: получено результатов: '+str(len(search('учебные материалы',3,self.collect_stop,manual=True,report=self.auto_messages.put))))
    def alice_check(self):
        if self.busy or self.auto['enabled']:
            QMessageBox.information(self,'Проверка','Сначала остановите самообучение и дождитесь завершения задач.'); return
        from .alice_browser import verify_connection
        self.collect_stop.clear()
        self.work('Инструмент',lambda:verify_connection(APP_HOME,self.collect_stop,self.auto_messages.put))
    def alice_auto(self):
        if self.busy or self.auto['enabled']:return
        from .alice_browser import collect
        if QMessageBox.question(self,'Разрешение','Правила сервиса разрешают автоматические запросы и использование ответов для обучения?')!=QMessageBox.StandardButton.Yes:return
        topic,ok=QInputDialog.getText(self,'Алиса','Тема обучения')
        if not ok or not topic.strip():return
        count,ok=QInputDialog.getInt(self,'Алиса','Количество примеров',10,1,50)
        if not ok:return
        inp,ok=QInputDialog.getText(self,'Алиса','CSS-селектор поля ввода',text='textarea, [contenteditable="true"]')
        if not ok or not inp.strip():return
        ans,ok=QInputDialog.getText(self,'Алиса','CSS-селектор сообщений Алисы',text='[data-message-author-role="assistant"], [data-role="assistant"]')
        if not ok or not ans.strip():return
        self.collect_stop.clear(); self.model=None; self.tokenizer=None
        self.work('Инструмент',lambda:'Ответ сохранён для проверки: '+str(collect(APP_HOME,topic,count,True,self.collect_stop,inp,ans,report=self.auto_messages.put)))
    def manual_prompt(self):
        from .teacher_engine import prompt
        topic,ok=QInputDialog.getText(self,'Учебный запрос','Тема обучения')
        if not ok or not topic.strip():return
        count,ok=QInputDialog.getInt(self,'Учебный запрос','Количество примеров',10,1,50)
        if not ok:return
        try: text=prompt(topic,count)
        except ValueError as e: QMessageBox.warning(self,'Учитель',str(e)); return
        QApplication.clipboard().setText(text)
        self.result_dialog('Учебный запрос','Запрос скопирован. Отправьте его любому выбранному источнику. Проверьте права использования и факты, затем импортируйте JSON.\n\n'+text)
    def import_json_dialogues(self, files=None):
        if self.busy or self.auto['enabled']:
            QMessageBox.information(self,'Импорт','Остановите самообучение и дождитесь завершения операций.'); return
        if files is None: files,_=QFileDialog.getOpenFileNames(self,'Импорт диалогов','','JSON (*.json *.jsonl)')
        if not files:return
        if QMessageBox.question(self,'Проверка материалов','Вы проверили ответы и имеете право использовать их для обучения?')!=QMessageBox.StandardButton.Yes:return
        from .json_import import import_files
        self.collect_stop.clear()
        self.work('Импорт',lambda:import_files(DATA_DIR,files,self.collect_stop,folder_name="manual_examples"))
    def manual_import(self):
        if self.busy or self.auto['enabled']:
            QMessageBox.information(self,'Учитель','Остановите самообучение и дождитесь завершения операций.'); return
        from .teacher_engine import parse, approve
        raw,ok=QInputDialog.getMultiLineText(self,'Импорт учебных примеров','Вставьте JSON-массив ответов')
        if not ok:return
        try: rows=parse(raw)
        except ValueError as e: QMessageBox.warning(self,'Учитель',str(e)); return
        preview='\n\n'.join(q+'\n'+a for q,a in rows)
        self.result_dialog('Проверка диалогов',preview)
        if QMessageBox.question(self,'Проверка материалов',f'Примеров: {len(rows)}. Вы проверили все ответы и имеете право использовать их для обучения?')!=QMessageBox.StandardButton.Yes:return
        try: n=approve(DATA_DIR,rows,permitted=True,manual=True)
        except (ValueError,OSError) as e: QMessageBox.warning(self,'Учитель',str(e)); return
        self.result_dialog('Импорт учебных примеров',f'Добавлено новых диалогов: {n}. Запустите SFT во вкладке Обучение. Веса пока не изменены.')
        self.refresh_files(); self.refresh_library()
    def ollama_manage(self):
        if not self.local_teacher_ready(): return
        from .ollama_manager import inventory
        self.work('Список Ollama',inventory)
    def ollama_uninstall(self):
        if not self.local_teacher_ready(): return
        if QMessageBox.question(self,'Удаление Ollama','Удалить приложение Ollama через Windows? Оно может использоваться другими программами. Сначала удалите ненужные модели отдельно. Пользовательские файлы не очищаются автоматически.')!=QMessageBox.StandardButton.Yes: return
        from .ollama_manager import uninstall
        self.work('Учитель',uninstall)
    def ollama_remove_choice(self,rows):
        if not rows:
            QMessageBox.information(self,'Ollama','Нет установленных моделей.'); return
        labels=[f'{name} — {size/2**30:.2f} ГБ' for name,size in rows]
        label,ok=QInputDialog.getItem(self,'Модели Ollama','Выберите модель для удаления с диска',labels,0,False)
        if not ok:return
        name=rows[labels.index(label)][0]
        if QMessageBox.question(self,'Удаление модели',f'Удалить {name}? Модель потребуется скачать заново. Другие приложения также потеряют доступ к ней.')!=QMessageBox.StandardButton.Yes:return
        from .ollama_manager import remove_model
        self.work('Учитель',lambda:remove_model(name))
    def system_health(self):
        from .system_health import report
        self.work('Инструмент',report)
    def install_ollama(self):
        if self.busy or self.auto['enabled']:return
        if QMessageBox.question(self,'Ollama','Установить Ollama через Windows Package Manager?')!=QMessageBox.StandardButton.Yes:return
        from .system_health import install_ollama
        self.work('Инструмент',install_ollama)
    def local_teacher_ready(self):
        if self.busy or self.auto['enabled']:
            QMessageBox.information(self,'Ollama','Остановите текущие операции и самообучение.'); return False
        self.model=None; self.tokenizer=None; self.collect_stop.clear(); return True
    def local_teacher_select(self):
        if not self.local_teacher_ready():return
        from .local_teacher import installed
        self.work('Выбор учителя',installed)
    def local_teacher_pull(self):
        if self.closing or self.auto['enabled']:return
        from .local_teacher import MODELS,recommend,normalize_model
        import psutil
        model,ok=QInputDialog.getItem(self,'Ollama','Модель из каталога или точное имя модели',list(MODELS),MODELS.index(recommend(psutil.virtual_memory().total/2**30)),True)
        if ok and model.strip():
            try: model=normalize_model(model.strip())
            except ValueError as exc: self.result_dialog('Ollama',str(exc)); return
            try:self.downloads.add(model)
            except ValueError as exc:self.result_dialog('Ollama',str(exc)); return
            self.start_next_download()
    def download_queue_report(self):
        self.result_dialog('Очередь загрузок',self.downloads.summary())
    def pause_downloads(self):
        self.downloads.pause()
        if 'Загрузка учителя' in self.busy:self.collect_stop.set()
        self.auto_log.appendPlainText('Пауза загрузок Ollama запрошена.','warning')
    def resume_downloads(self):
        self.downloads.resume(); self.start_next_download()
    def clear_download_queue(self):
        self.downloads.clear()
        if 'Загрузка учителя' not in self.busy:
            self.teacher_status.setText('Очередь очищена. Проверьте установленного учителя перед обучением.')
        self.auto_log.appendPlainText('Ожидающие загрузки удалены из очереди; файлы моделей не удалены.','info')
    def start_next_download(self):
        if self.closing or self.busy or self.auto['enabled']:return
        model=self.downloads.start()
        if not model:return
        from .local_teacher import pull
        self.collect_stop.clear(); self.model=None; self.tokenizer=None
        self.teacher_progress.setRange(0,0); self.teacher_status.setText('Загрузка: '+model)
        self.work('Загрузка учителя',lambda:(pull(model,self.collect_stop,self.auto_messages.put),model))
    def local_teacher_generate(self):
        if not self.local_teacher_ready():return
        from .local_teacher import generate
        topic,ok=QInputDialog.getText(self,'Ollama','Тема учебных диалогов')
        if not ok or not topic.strip():return
        count,ok=QInputDialog.getInt(self,'Ollama','Количество диалогов',5,1,10)
        if ok:
            cfg=self.cfg(); model=cfg.get('local_teacher_model','qwen2.5:1.5b')
            self.work('Учитель',lambda:generate(APP_HOME,model,topic,count,int(cfg.get('cpu_threads',4)),self.collect_stop))
    def local_teacher_unload(self):
        if not self.local_teacher_ready():return
        from .local_teacher import unload
        model=self.cfg().get('local_teacher_model','qwen2.5:1.5b')
        self.work('Учитель',lambda:(unload(model) or 'Учитель выгружен'))
    def teacher(self):
        from .adaptive import teacher_example
        model,ok=QInputDialog.getText(self,'Учитель','Модель Ollama')
        if not ok or not model:return
        topic,ok=QInputDialog.getText(self,'Учитель','Тема')
        if ok and topic:self.work('Инструмент',lambda:teacher_example(model,topic,self.store,DATA_DIR))
    def import_web(self):
        from .knowledge import fetch_page
        url,ok=QInputDialog.getText(self,'Источник','Адрес страницы')
        if ok and url:self.work('Инструмент',lambda:self.store.add(url,fetch_page(url)))
    def add_dialogue(self):
        if 'Обучение' in self.busy:return
        q,ok=QInputDialog.getText(self,'Диалог','Вопрос')
        if not ok or not q:return
        a,ok=QInputDialog.getMultiLineText(self,'Диалог','Ответ')
        if ok and a:
            with (DATA_DIR/'dialogues.txt').open('a',encoding='utf-8') as f:f.write(f'\nПользователь: {q}\nАссистент: {a}\n')
            self.refresh_files(); self.refresh_library()
    def audit_sft(self):
        from .sft import pairs
        self.work('Инструмент',lambda:f'Уникальных пар: {len(pairs(DATA_DIR))}. Для SFT необходимо минимум 5 разных вопросов.')
    def train_sft(self,automatic=False,selected_paths=None):
        if self.busy or (self.auto['enabled'] and not automatic):
            QMessageBox.information(self,'SFT','Остановите самообучение и дождитесь завершения операций.'); return
        from .sft import run
        cfg=self.cfg(); folder=self.model_folder()
        cfg["hybrid_gate"]=bool(automatic and self.auto.get("hybrid_gate",False))
        if not automatic and selected_paths is None and QMessageBox.question(self,'SFT','Обучить текущую модель на проверенных диалогах?')!=QMessageBox.StandardButton.Yes:return
        if automatic:
            cfg.update(cpu_threads=max(1,(os.cpu_count() or 1)*self.auto['cpu']//100),gpu_memory_percent=self.auto['gpu'],ram_limit_gb=self.auto['ram'])
        self.corpus_info.setText(f'Выбранный источник SFT: {len(selected_paths)} файлов' if selected_paths is not None else f'SFT: вся база знаний • {self.corpus_count} файлов')
        self.model=None; self.tokenizer=None; self.stop.clear(); self.auto_running=automatic
        self.train_done=0; self.train_total=0; self.train_clock=time.monotonic(); self.train_progress.setFormat('%p%'); self.train_progress.setRange(0,0)
        if not automatic:self.show_page('Обучение')
        def worker():
            from .runtime import Redirect
            old=sys.stdout
            try:
                sys.stdout=Redirect(self.q)
                if automatic:
                    from .sft import pairs,split_pairs
                    try:split_pairs(pairs(DATA_DIR,self.stop))
                    except ValueError:return 'SFT пропущено: недостаточно разных диалогов; следующий цикл — обычное обучение.'
                return run(APP_HOME,folder,cfg,self.stop,lambda e:self.q.put(('metric',e)),selected_paths=selected_paths)
            finally:sys.stdout=old
        self.work('Обучение',worker)
    def audit_dataset(self):
        from .dataset_clean import audit
        self.work('Инструмент',lambda:audit(corpus_paths(DATA_DIR)))
    def export_data(self):
        from .dataset import export_dataset
        path,_=QFileDialog.getSaveFileName(self,'Экспорт','','TXT (*.txt)')
        if path:self.work('Инструмент',lambda:export_dataset(list(DATA_DIR.glob('*.txt')),Path(path)))
    def finished(self,key,result):
        ok,value=result
        if key=='chat_progress':
            if not self.closing:
                cursor=self.reason_view.textCursor(); cursor.movePosition(cursor.MoveOperation.End); cursor.insertText(str(value)); self.reason_view.setTextCursor(cursor)
                if len(self.reason_view.toPlainText())>16000:self.reason_view.setPlainText(self.reason_view.toPlainText()[-16000:])
            return
        if key=='ev_progress':
            if not self.closing:
                self.ev_log.appendPlainText(str(value)); self.ev_state.setText(str(value))
                match=re.match(r'Раунд (\d+)/(\d+):',str(value))
                if match:
                    self.ev_progress.setRange(0,int(match[2])); self.ev_progress.setValue(int(match[1]))
            return
        if key=='voice_progress':
            if not self.closing:self.voice_info.setText(value); self.chat_voice_status.setText(value)
            return
        if self.closing:
            self.busy.discard(key); return
        if key in ('Обучение','Сбор знаний','Учитель','Загрузка учителя','Диалог учителя','Алиса','Оценка'): self.drain_training_events(final=True)
        outcome=None
        if self.activity.operation==key:
            outcome=self.activity.finish(ok,value)
            if outcome:
                self.auto_last.setText('Последнее обучение: '+outcome['summary'][:500]); self.auto_last.setToolTip(outcome['summary'])
                self.auto_log.appendPlainText(outcome['summary'],'success' if outcome['checkpoint_updated'] and ok else 'warning')
                try:persist(self.auto_last_path,outcome)
                except OSError as exc:self.auto_log.appendPlainText('Ошибка сохранения отчёта: '+str(exc),'warning')
        self.busy.discard(key); self.status.setText('● '+(', '.join(sorted(self.busy)) or 'Готов'))
        if key=='Список моделей развития':
            if ok:
                for combo in (self.ev_student,self.ev_teachers,self.ev_reviewer):
                    old=combo.currentText(); combo.clear(); combo.addItems(list(value)); combo.setEditText(old)
                self.ev_log.appendPlainText('Доступные модели: '+(', '.join(value) or 'нет'))
            else:self.ev_log.appendPlainText('Ошибка списка моделей: '+str(value))
        elif key=='Подбор учителей':
            if ok:
                self.ev_roles.setText('Ученик: '+value[0]+' | Учитель: '+value[1]+' | Рецензент: '+value[2]); self.ev_practice.setChecked(len(set(value))==1); self.ev_student.setEditText(value[0]); self.ev_teachers.setEditText(value[1]); self.ev_reviewer.setEditText(value[2]); self.ev_log.appendPlainText('Подобран режим самопроверки: независимой оценки нет.' if len(set(value))==1 else 'Подобраны разные модели. Проверьте роли перед запуском.')
            else:self.ev_log.appendPlainText('Ошибка подбора: '+str(value))
        elif key=='Развитие':
            if self.ev_active:
                self.ev_active=False; self.ev_state.setText(str(value) if ok else 'Сеанс остановлен: '+str(value)); self.ev_progress.setRange(0,1); self.ev_progress.setValue(0)
            self.ev_log.appendPlainText(str(value) if ok else ('Остановлено' if self.collect_stop.is_set() else 'Ошибка: '+str(value)))
            if self.ev_schedule:
                if not ok or self.collect_stop.is_set():self.ev_schedule=None
                elif self.ev_schedule['remaining']>0:
                    self.ev_due=time.monotonic()+self.ev_schedule['interval']; self.ev_log.appendPlainText('Следующий сеанс после паузы.')
                else:self.ev_schedule=None
        elif key=='Импорт':
            self.refresh_files(); self.refresh_library()
            self.status.setText('Импорт завершён' if ok else 'Ошибка импорта'); QMessageBox.information(self,'Результат обработки файлов',str(value))
        elif key=='Чат':
            self.reason_view.appendPlainText('\nОтвет завершён.' if ok else '\nОшибка обработки.')
            self.messages.append(('NEXUS',str(value) if ok else 'Ошибка: '+str(value))); self.render_chat()
            was_voice=self.voice_turn; self.voice_turn=False
            if was_voice and self.voice_session and self.voice_interrupted.is_set():
                self.voice_interrupted.clear(); self.voice_stop.clear(); self.listen(); return
            if was_voice and self.voice_session and ok and not self.voice_stop.is_set():
                self.listen(); return
            if ok and (self.speech.isChecked() or self.loop.isChecked()) and not (was_voice and self.voice_stop.is_set()):
                from .neural_voice import speak_config
                self.speech_stop.clear(); self.voice_info.setText('NEXUS говорит…'); self.chat_voice_status.setText('NEXUS говорит…')
                self.work('Озвучивание',lambda:speak_config(str(value).split('\n\nЛокальная модель:')[0],self.cfg(),self.speech_stop))
            elif was_voice: self.voice_session=False; self.voice_info.setText('Диалог завершён' if ok else 'Ошибка ответа: '+str(value)); self.chat_voice_status.setText(self.voice_info.text())
        elif key=='Голоса' and ok:
            self.tts.clear(); self.tts.addItem('Автоматически',None)
            for name,vid in value:self.tts.addItem(name,vid)
            self.tts.setCurrentIndex(max(0,self.tts.findData(self.cfg().get('tts_voice'))))
        elif key=='Озвучивание':
            if ok and self.loop.isChecked() and not self.speech_stop.is_set(): self.listen()
            else: self.voice_session=False; self.voice_info.setText('Озвучивание завершено' if ok else 'Ошибка озвучивания: '+str(value))
        elif key=='Обучение':
            self.train_progress.setFormat('%p%'); self.train_progress.setRange(0,self.train_total or 1); self.train_progress.setValue(self.train_done); self.log.appendPlainText(str(value) if ok else 'Ошибка: '+str(value))
            if self.auto_running:
                self.auto_progress.setFormat('%p%'); self.auto_progress.setRange(0,self.train_total or 1); self.auto_progress.setValue(self.train_done)
                self.auto_status.setText(str(value) if ok else 'Ошибка обучения: '+str(value)); self.auto_log.appendPlainText(self.auto_status.text(),'info' if ok and outcome and outcome['checkpoint_updated'] else 'warning'); self.next_auto=time.monotonic()+60*self.auto['minutes']
                self.auto_wait_reason='Ожидание нового цикла'
                if ok and str(value).startswith('SFT пропущено') and self.auto['enabled'] and not self.stop.is_set():
                    self.auto_force_corpus=True; self.next_auto=0; self.auto_wait_reason='Переход к обучению на тексте'
                elif ok and self.auto['enabled'] and not self.stop.is_set() and self.auto.get('evaluate',True) and outcome and outcome['checkpoint_updated']:
                    self.auto_eval_pending=True; self.next_auto=0
            self.auto_running=False
        elif key=='Диалог учителя':
            self.refresh_files(); self.refresh_library()
            self.auto_log.appendPlainText(str(value) if ok else 'Учитель: ошибка: '+str(value))
            if not ok and not self.collect_stop.is_set():
                self.set_auto(False,reason='Самообучение остановлено: учитель недоступен. '+str(value))
            self.next_auto=0 if self.auto['web'] or self.auto['learn'] else time.monotonic()+60*self.auto['minutes']
        elif key=='Алиса':
            self.auto_log.appendPlainText(str(value) if ok else 'Алиса: ошибка, автоматические запросы отключены: '+str(value))
            if not ok and not self.collect_stop.is_set():
                self.auto['alice']=False; self.auto_checks['alice'].setChecked(False)
                self.auto_path.write_text(json.dumps(self.auto,ensure_ascii=False,indent=2),encoding='utf-8')
            self.next_auto=0 if self.auto['web'] or self.auto['learn'] else time.monotonic()+60*self.auto['minutes']
        elif key=='Сбор знаний':
            self.refresh_files(); self.refresh_library()
            self.auto_progress.setRange(0,1); self.auto_progress.setValue(0)
            if self.collect_stop.is_set() or not self.auto['enabled']:
                self.auto_status.setText('Поиск остановлен; сохранено новых материалов: '+str(value) if ok else 'Поиск остановлен')
                self.auto_pending=False; self.collected_ready=False
            else:
                self.auto_status.setText(f'Новых источников: {value}' if ok else 'Источники недоступны'); self.auto_log.appendPlainText(self.auto_status.text()+' • файлов в базе: '+str(self.corpus_count),'info'); self.auto_wait_reason='Поиск завершён, ожидание нового цикла'
                if not ok:self.auto_log.appendPlainText('Ошибка поиска: '+str(value))
                if self.corpus_count and self.auto['learn']:
                    if not ok or not value:self.auto_log.appendPlainText('Продолжаем обучение на ранее сохранённых материалах.')
                    self.auto_pending=True; self.collected_ready=True; self.next_auto=0; self.auto_wait_reason='Подготовка обучения на материалах'
                else:
                    self.auto_pending=False; self.collected_ready=False
                    self.next_auto=time.monotonic()+60*self.auto['minutes']
                    if not self.corpus_count:self.auto_wait('Нет материалов; повторный поиск позже.')
        elif key=='Диагностика':
            self.hw_result=value if ok else {}; self.hw.setPlainText(json.dumps(value,ensure_ascii=False,indent=2))
            if ok:(APP_HOME/'hardware_report.json').write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
        elif key=='Оценка':
            if self.auto_running:
                self.auto_running=False; self.auto_log.appendPlainText(str(value) if ok else 'Ошибка оценки: '+str(value)); self.auto_wait_reason='Оценка завершена' if ok else 'Ошибка оценки; ожидание повтора'; self.next_auto=time.monotonic()+60*self.auto['minutes']
            self.tool_out.setPlainText(str(value))
            if ok:
                r=self.evolution_status(); self.evolution_info.setText(r['reason']); self.tool_out.appendPlainText('\nРазвитие: '+r['reason'])
                if self.auto['enabled']:self.auto_log.appendPlainText('Развитие: '+r['reason'])
        elif key=='Список Ollama':
            if ok:self.ollama_remove_choice(value)
            else:QMessageBox.warning(self,'Ollama',str(value))
        elif key=='Выбор учителя':
            if ok and value:
                model,chosen=QInputDialog.getItem(self,'Ollama','Установленные модели',value,0,False)
                if chosen:self.save_cfg(local_teacher_model=model); self.teacher_status.setText('Выбранный учитель: '+model)
            else:self.result_dialog('Ollama', 'Нет установленных моделей' if ok else 'Ошибка: '+str(value))
        elif key=='Проверка учителя':
            if self.auto['enabled']:
                if ok:
                    self.auto_teacher_verified=True
                    self.auto_log.appendPlainText('Учитель установлен: '+str(value),'success')
                else:self.set_auto(False,reason='Самообучение остановлено: '+str(value))
        elif key=='Загрузка учителя':
            self.teacher_progress.setRange(0,100)
            if ok and isinstance(value,tuple):
                value,model=value; self.downloads.finish()
                self.save_cfg(local_teacher_model=model); self.teacher_progress.setValue(100)
                self.teacher_status.setText('Учитель установлен: '+model)
                self.auto_log.appendPlainText(str(value),'success')
            else:
                reason='Загрузка приостановлена пользователем' if self.collect_stop.is_set() else 'Ошибка загрузки: '+str(value)
                self.downloads.retry_active(reason); self.teacher_progress.setValue(0)
                self.teacher_status.setText(reason+' • Продолжить загрузки')
                self.auto_log.appendPlainText(reason+'; очередь на паузе.','warning')
            self.result_dialog('Ollama',str(value) if ok else reason)
        elif key=='Учитель':
            self.result_dialog('Ollama',str(value) if ok else ('Операция остановлена' if self.collect_stop.is_set() else 'Ошибка: '+str(value)))
        elif key=='Автокопирование':self.log.appendPlainText(('Резервная копия: ' if ok else 'Ошибка копирования: ')+str(value))
        elif key=='Инструмент':self.result_dialog('Результат операции',str(value))
        elif key=='Поиск':self.knowledge.setPlainText('\n\n'.join(s+'\n'+b for s,b in value) if ok else str(value))
        elif key=='Загрузка голоса':self.voice_info.setText('Модель готова' if ok else 'Ошибка загрузки: '+str(value))
        elif key=='Калибровка':
            if ok:self.threshold.setValue(value); self.save_cfg(voice_threshold=value); self.voice_info.setText(f'Порог: {value}')
            else:self.voice_info.setText(str(value))
        elif key=='Микрофон':
            self.voice_info.setText(('Запись остановлена' if self.voice_stop.is_set() else 'Речь не распознана. Проверьте микрофон и чувствительность.') if ok and not value else ('Распознано: '+str(value) if ok else 'Ошибка микрофона: '+str(value)))
            if ok and value and not self.voice_stop.is_set():
                if str(value).strip().casefold() in ('стоп','закончи разговор','останови разговор'):
                    self.stop_voice()
                else:
                    self.entry.setPlainText(value); self.show_page('Чат'); self.chat_tabs.setCurrentIndex(0)
                    self.voice_turn=True; self.voice_info.setText('NEXUS думает…'); self.chat_voice_status.setText('NEXUS думает…'); self.universal_answer()
                    if 'Чат' not in self.busy: self.voice_turn=False; self.voice_session=False
            else: self.voice_session=False; self.chat_voice_status.setText(self.voice_info.text())
        elif key in ('Тест микрофона','Тест голоса'):
            self.voice_info.setText(str(value or 'Проверка озвучивания завершена') if ok else 'Ошибка: '+str(value))
        elif not ok:QMessageBox.warning(self,'NEXUS',str(value))
        if not self.voice_session and self.voice_source and not (self.busy & {"Чат","Микрофон"}):self.close_voice_source()
        self.storage_auto_cleanup()
        self.sync_controls()
    @staticmethod
    def friendly_log(line):
        for a,b in [('train loss','ошибка обучения'),('val loss','ошибка проверки'),('Batch Size','размер пакета'),('Early stopping','Досрочная остановка: нет улучшений'),('Checkpoint','Контрольная точка'),('Контроль loss','Проверка ошибки')]:line=line.replace(a,b)
        return line
    def drain_training_events(self,final=False):
        changed=False
        for _ in range(max(250,self.q.qsize()) if final else 250):
            try:kind,value=self.q.get_nowait()
            except queue.Empty:break
            if kind=='metric':
                event=value; tag=event['kind']
                if self.activity.operation=='Обучение':
                    if tag=='step':self.activity.event('Вычисление шагов',event['done'],event['total'])
                    elif tag=='plan':self.activity.event('План вычислений',0,event['total'])
                    elif tag=='phase':self.activity.event(event['message'])
                    elif tag=='tokenize':self.activity.event(f"Токенизация материала {event['file']}/{event['files']}")
                    elif tag=='eval':self.activity.event('Получена оценка ошибки')
                if tag=='tokenize':
                    percent=int(100*event['done']/max(1,event['total']))
                    msg=f"Токенизация: {percent}% • материал {event['file']}/{event['files']} • {event['speed']:.0f} симв/с • осталось ~{event['eta']:.0f} с • кеш: {event['hits']} блоков"
                    self.train_progress.setRange(0,100); self.train_progress.setValue(percent); self.train_progress.setFormat(msg)
                    if self.auto_running:
                        self.auto_progress.setRange(0,100); self.auto_progress.setValue(percent); self.auto_status.setText(msg)
                    continue
                if tag=='phase':
                    self.train_progress.setRange(0,0); self.train_progress.setFormat('Выполняется этап…')
                    self.log.appendPlainText(event['message'])
                    if self.auto_running:
                        self.auto_log.appendPlainText(event['message'])
                        if not self.stop.is_set() or 'сохранение' in event['message'].lower():self.auto_status.setText(event['message'])
                    continue
                self.metrics.add(event); changed=True
                if tag=='plan':
                    self.train_progress.setFormat('%p%')
                    self.train_total=event['total']; self.train_done=0; self.train_clock=time.monotonic()
                    self.train_progress.setRange(0,self.train_total); self.train_progress.setValue(0)
                elif tag=='step':
                    self.train_done=event['done']; self.train_total=event['total']
                    self.train_progress.setFormat('%p%'); self.train_progress.setRange(0,self.train_total); self.train_progress.setValue(self.train_done)
                    if self.auto_running:
                        self.auto_progress.setFormat('%p%'); self.auto_progress.setRange(0,self.train_total); self.auto_progress.setValue(self.train_done)
                        if not self.stop.is_set():
                            self.auto_status.setText(f"Шаг {self.train_done}/{self.train_total} • итерация {event['iteration']} • ошибка {event['loss']:.4f}")
                continue
            line=str(value)
            self.log.appendPlainText(self.friendly_log(line))
            if self.auto_running:
                self.auto_log.appendPlainText(self.friendly_log(line))
                if line.strip():
                    self.activity.event(self.friendly_log(line))
                    self.auto_status.setText(self.friendly_log(line)[:400])
        if changed:
            for graph in (self.loss,self.auto_loss):
                if graph.isVisible():graph.update()
        for _ in range(max(100,self.auto_messages.qsize()) if final else 100):
            try:msg=self.auto_messages.get_nowait()
            except queue.Empty:break
            self.auto_log.appendPlainText(msg)
            if 'Загрузка учителя' in self.busy:
                self.teacher_status.setText(str(msg))
                if 'Повтор ' in str(msg) or 'попытка ' in str(msg):self.teacher_progress.setRange(0,0)
                match=re.search(r'(\d+(?:\.\d+)?)%$',str(msg))
                if match:self.teacher_progress.setRange(0,100); self.teacher_progress.setValue(max(0,min(100,int(float(match.group(1))))))
            if self.auto['enabled'] and not self.collect_stop.is_set():
                self.auto_status.setText(msg); self.activity.event(msg)
    def autonomous_train(self):
        from .autonomous_engine import choose_training
        mode=choose_training(self.auto.get('sft',True),self.auto_sft_next,(self.model_folder()/'latest.pt').exists())
        self.auto_sft_next=not self.auto_sft_next
        if mode=='sft':
            self.auto_log.appendPlainText('Цикл SFT: обучение на диалогах')
            self.train_sft(True)
        else:self.train(True)
    def auto_wait(self,reason):
        if self.auto_wait_reason!=reason:self.auto_log.appendPlainText(reason,'warning')
        self.auto_wait_reason=reason; self.auto_status.setText(reason)

    def update_auto_live(self):
        if self.activity.operation:text=self.activity.live()
        elif self.auto['enabled']:
            if not self.auto['night'] and not 7<=datetime.datetime.now().hour<23:text='Ночной режим отключён: ожидание 07:00'
            elif self.busy:text='Ожидание завершения: '+', '.join(sorted(self.busy))
            else:text=self.auto_wait_reason+' • следующий запуск через '+duration(self.next_auto-time.monotonic())
        else:text='Нет активной операции. Веса не обучаются.'
        if self.auto_live.text()!=text:self.auto_live.setText(text)

    def ui_performance_report(self):
        self.result_dialog('Производительность интерфейса',self.tick_metrics.report())

    def tick(self):
        if self.closing:return
        started=time.perf_counter()
        try:self.scheduler_tick()
        except Exception as exc:
            msg='Ошибка планировщика: '+type(exc).__name__+': '+str(exc)
            if self.auto['enabled']:self.set_auto(False,reason=msg)
            elif self.auto_tick_error!=msg:self.auto_log.appendPlainText(msg,'warning')
            self.auto_tick_error=msg
        finally:
            self.update_auto_live()
            self.tick_metrics.add(time.perf_counter()-started)

    def scheduler_tick(self):
        import psutil
        if self.closing or self.storage_dialog_open:return
        if self.auto['enabled'] and self.downloads.blocks_learning():
            self.set_auto(False,reason='Самообучение остановлено: есть незавершённые загрузки учителей.')
        self.start_next_download()
        if self.ev_schedule and not self.busy and not self.auto['enabled'] and time.monotonic()>=self.ev_due:
            self.ev_schedule['remaining']-=1
            self.ev_launch(*self.ev_schedule['args'])
        if time.monotonic()>=self.next_storage_cleanup:self.storage_auto_cleanup()
        if not self.busy and time.monotonic()>=self.next_backup_check:
            self.next_backup_check=time.monotonic()+3600
            from .stability import backup_due,auto_backup
            if self.cfg().get('daily_backup',False) and backup_due(APP_HOME):self.work('Автокопирование',lambda:auto_backup(APP_HOME))
        self.sync_controls()
        if time.monotonic()>=self.next_hardware_poll:
            self.next_hardware_poll=time.monotonic()+2
            cpu=int(psutil.cpu_percent()); ram=psutil.virtual_memory(); self.meters['CPU'].setValue(cpu); self.meters['RAM'].setValue(int(ram.percent)); self.meters['RAM'].setFormat(f'{ram.used/2**30:.1f} / {ram.total/2**30:.1f} ГБ • %p%'); self.meters['GPU'].setFormat('Нет измерения'); self.meters['GPU'].setValue(0)
            sample=self.nvidia_monitor.sample()
            if sample:
                gpu,used,total,temp=sample; self.meters['GPU'].setFormat('%p%'); self.meters['GPU'].setValue(gpu); self.gpu_info.setText(f'VRAM {used/2**30:.2f} / {total/2**30:.2f} ГБ • {temp} °C')
            else: self.gpu_info.setText('Нет данных мониторинга NVIDIA')
            self.resource_history.add(cpu,ram.percent,sample[0] if sample else None)
            try:self.process_info.setText(f'Память приложения (RSS): {psutil.Process().memory_info().rss/2**20:.0f} МБ • без отдельных процессов Ollama')
            except (psutil.Error,OSError):self.process_info.setText('Память приложения: нет данных')
            if self.resource_graph.isVisible():self.resource_graph.update()
        self.drain_training_events()
        allowed=self.auto['night'] or 7<=datetime.datetime.now().hour<23
        if not allowed:
            if self.auto_running:self.stop.set()
            if self.busy & {'Сбор знаний','Алиса','Диалог учителя'}:self.collect_stop.set()
            if self.auto['enabled']:self.auto_status.setText('Ожидание 07:00')
        if not self.auto['enabled'] or not allowed or time.monotonic()<self.next_auto or self.busy & {'Сбор знаний','Чат','Микрофон','Диалог учителя','Алиса'} or 'Обучение' in self.busy or 'Диагностика' in self.busy or 'Оценка' in self.busy:return
        if self.busy:return
        requires_teacher=self.auto.get('local_dialogue',False) or self.auto.get('hybrid_gate',False)
        if requires_teacher and not self.auto_teacher_verified:
            from .local_teacher import require_installed
            model=self.cfg().get('local_teacher_model','qwen2.5:1.5b')
            self.auto_status.setText('Проверка выбранного учителя: '+model)
            self.work('Проверка учителя',lambda:require_installed(model)); return
        if not self.auto_ready_announced:
            self.auto_ready_announced=True
            self.auto_log.appendPlainText('Запуск цикла самообучения'+(' с проверенным учителем.' if requires_teacher else ' без Ollama: используются выбранные независимые источники.'),'info')
        if self.auto_eval_pending:
            self.auto_eval_pending=False
            if (self.model_folder()/'latest.pt').exists():
                from .evaluation_engine import inspect
                folder=self.model_folder(); cfg=self.cfg(); cfg.update(cpu_threads=max(1,(os.cpu_count() or 1)*self.auto['cpu']//100),gpu_memory_percent=self.auto['gpu'],ram_limit_gb=self.auto['ram'])
                self.model=None; self.tokenizer=None; self.stop.clear(); self.auto_running=True; self.auto_status.setText('Оценка сохранённой модели'); self.work('Оценка',lambda:inspect(folder,cfg,self.stop)); return
        self.next_auto=time.monotonic()+60*self.auto['minutes']; topics=[t.strip() for t in self.auto['topics'].split(',') if t.strip()]
        if self.auto_force_corpus:
            if psutil.virtual_memory().percent>=85:self.auto_wait('Ожидание свободной ОЗУ перед обучением на тексте.'); return
            self.auto_force_corpus=False; self.train(True); return
        has_sources=bool(self.auto['web'] or self.auto.get('auto_hf') or self.auto.get('extra_sources'))
        if self.auto_pending and getattr(self,'collected_ready',False):
            if psutil.virtual_memory().percent>=85:self.auto_wait('Ожидание свободной ОЗУ перед обучением.'); return
            self.auto_pending=False; self.collected_ready=False; self.auto_status.setText('Обучение весов…'); self.autonomous_train(); return
        if self.auto.get('local_dialogue',False) and self.teacher_turn and topics and (self.model_folder()/'latest.pt').exists():
            from .teacher_dialogue import cycle
            self.teacher_turn=False; self.collect_stop.clear(); self.model=None; self.tokenizer=None
            folder=self.model_folder(); cfg=self.cfg(); cfg.update(cpu_threads=max(1,(os.cpu_count() or 1)*self.auto['cpu']//100),gpu_memory_percent=self.auto['gpu'],ram_limit_gb=self.auto['ram'])
            topic=self.learning_topic(topics)
            self.auto_status.setText('Ollama: диалог с учеником'); self.work('Диалог учителя',lambda:self.teacher_cycle(folder,cfg,topic)); return
        if self.auto.get('alice',False) and self.alice_turn and topics and psutil.virtual_memory().percent<85:
            from .alice_scheduler import cycle
            self.alice_turn=False; self.collect_stop.clear(); self.model=None; self.tokenizer=None
            self.auto_status.setText('Алиса: сбор учебных ответов')
            if self.auto.get('alice_dialogue'):
                from .alice_dialogue import cycle as dialogue
                folder=self.model_folder(); cfg=self.cfg(); cfg.update(cpu_threads=max(1,(os.cpu_count() or 1)*self.auto['cpu']//100),gpu_memory_percent=self.auto['gpu'],ram_limit_gb=self.auto['ram'])
                topic=self.learning_topic(topics); self.work('Алиса',lambda:dialogue(APP_HOME,folder,topic,cfg,self.collect_stop,self.auto_messages.put))
            else:self.work('Алиса',lambda:cycle(APP_HOME,topics,True,self.collect_stop,report=self.auto_messages.put))
            return
        self.teacher_turn=True; self.alice_turn=True
        if has_sources and topics and psutil.virtual_memory().percent<85:
            topic=self.learning_topic(topics); self.auto_status.setText('Изучаю: '+topic); self.collect_stop.clear(); self.work('Сбор знаний',lambda:self.collect_extended(topic))
        elif self.auto['learn'] and (not has_sources or not topics) and psutil.virtual_memory().percent<85:
            self.auto_pending=False; self.refresh_files(); self.autonomous_train()
        elif psutil.virtual_memory().percent>=85:self.auto_wait('Ожидание свободной ОЗУ: занято 85% или больше.')
        elif not topics:self.auto_wait('Нет тем для самообучения. Укажите темы в настройках.')
        elif self.auto.get('local_dialogue') and not (self.model_folder()/'latest.pt').exists():self.auto_wait('Нет собственной обученной модели для диалога с учителем. Включите обучение нейросети.')
        else:self.auto_wait('Нет доступного этапа; проверьте настройки самообучения.')
    def show_learning_plan(self):
        from .learning_plan import describe
        topics=[x.strip() for x in self.auto.get('topics','').split(',') if x.strip()]
        self.result_dialog('План обучения',describe(self.model_folder(),topics))
    def learning_topic(self,topics):
        if self.auto.get('weak_topics',True):
            from .learning_plan import choose
            topic=choose(self.model_folder(),topics,self.topic_index,self.auto.get('curriculum',True))
            self.topic_index+=1
            return topic
        if self.auto.get('curriculum',True):
            from .curriculum import next_topic
            return next_topic(APP_HOME,topics)
        topic=topics[self.topic_index%len(topics)]; self.topic_index+=1
        return topic
    def collect_extended(self,topic):
        from .auto_sources import cycle,dataset_cycle
        from .cancellation import Cancelled,check
        count=0
        for enabled,fn in [(self.auto.get('auto_hf'),lambda:dataset_cycle(APP_HOME,DATA_DIR,self.auto['hf_spec'],self.collect_stop,self.auto_messages.put)),(self.auto.get('extra_sources'),lambda:cycle(APP_HOME,DATA_DIR,self.store,topic,self.collect_stop,self.auto_messages.put))]:
            check(self.collect_stop)
            if enabled:
                try:
                    result=fn(); self.auto_messages.put(str(result))
                    if isinstance(result,int):count+=result
                except Cancelled:raise
                except Exception as exc:self.auto_messages.put('Дополнительный источник: '+str(exc))
        if self.auto['web']:
            from .research_journal import investigate
            from .websearch import search
            from .deep_research import fetch_page
            from .keyless_search import google,searx
            def discover(q,n):
                for provider in (searx,google,search):
                    try:
                        rows=provider(q,n)
                        if rows:return rows
                    except Exception:continue
                return []
            found=investigate(APP_HOME,topic,discover,fetch_page,self.collect_stop,self.auto_messages.put)
            self.auto_messages.put(f'Журнал исследований: {found} новых непроверенных выдержек')
            count+=collect(topic,DATA_DIR,self.store,self.collect_stop,self.auto_messages.put)
        return count
    def teacher_cycle(self,folder,cfg,topic):
        from .teacher_dialogue import cycle
        result=cycle(APP_HOME,folder,cfg.get('local_teacher_model','qwen2.5:1.5b'),topic,dict(cfg,teacher_multiturn=True),self.collect_stop,self.auto_messages.put)
        if self.auto.get('study_evidence',True):
            from .study_review import review
            n=review(APP_HOME,cfg.get('local_teacher_model','qwen2.5:1.5b'),self.collect_stop,self.auto_messages.put)
            result+=f'; проверено по источникам (ручное принятие): {n}'
        if self.auto.get('verified_math',False):
            from .quality_engine import admit
            n=admit(APP_HOME,DATA_DIR,self.collect_stop,self.auto_messages.put)
            result+=f'; автоматически проверено: {n}'
        return result
    def closeEvent(self,event):
        self.nvidia_monitor.close()
        if not self.closing:
            self.closing=True
            self.downloads.save()
            self.timer.stop()
            self.stop.set(); self.collect_stop.set(); self.voice_stop.set(); self.speech_stop.set()
            self.auto_pending=False
            self.loop.setChecked(False)
            self.centralWidget().setEnabled(False)
            self.status.setText('Завершение работы: сохранение данных…')
        if any(worker.is_alive() for worker in self.workers.values()):
            event.ignore()
            if not getattr(self,'shutdown_timer',None):
                self.shutdown_timer=QTimer(self)
                self.shutdown_timer.timeout.connect(self.close)
                self.shutdown_timer.start(250)
            return
        if getattr(self,'shutdown_timer',None):self.shutdown_timer.stop()
        self.close_voice_source()
        from .shutdown import release_memory
        self.workers.clear()
        release_memory(self)
        event.accept()
def main():
    app=QApplication(sys.argv); app.setStyle('Fusion'); app.setStyleSheet(STYLE); w=Window(); w.show(); return app.exec()
