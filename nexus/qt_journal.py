from collections import deque
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QComboBox,QLabel,QTextBrowser,QPushButton,QApplication
from .journal import classify,render_event,datetime
class Journal(QWidget):
    def __init__(self):
        super().__init__(); self.events=deque(maxlen=1000); self.refresh_timer=QTimer(self); self.refresh_timer.setSingleShot(True); self.refresh_timer.timeout.connect(self.refresh); layout=QVBoxLayout(self); bar=QHBoxLayout(); self.stats=QLabel(); bar.addWidget(self.stats,1); self.filter=QComboBox()
        for label,key in [('Все','all'),('Успешно','success'),('Предупреждения','warning'),('Информация','info')]: self.filter.addItem(label,key)
        bar.addWidget(self.filter); copy=QPushButton('Копировать'); bar.addWidget(copy); layout.addLayout(bar); self.view=QTextBrowser(); layout.addWidget(self.view); self.filter.currentIndexChanged.connect(self.refresh); copy.clicked.connect(lambda:QApplication.clipboard().setText('\n'.join(t+' · '+{'warning':'Предупреждение','success':'Успешно','info':'Информация'}[k]+' · '+m for t,k,m in self.events))); self.refresh()
    def setReadOnly(self,value): self.view.setReadOnly(value)
    def appendPlainText(self,message,kind=None):
        message=str(message); self.events.append((datetime.now().strftime('%H:%M:%S'),kind or classify(message),message)); 
        if self.isVisible() and not self.refresh_timer.isActive():self.refresh_timer.start(300)
    def showEvent(self,event):
        super().showEvent(event); self.refresh()
    def refresh(self,*args):
        key=self.filter.currentData(); self.stats.setText(f'События: {len(self.events)}  |  Успешно: {sum(k=="success" for _,k,_ in self.events)}  |  Предупреждения: {sum(k=="warning" for _,k,_ in self.events)}'); self.view.setHtml(''.join(render_event(e,QApplication.instance().property("nexus_theme")=="light") for e in self.events if key in ('all',e[1]))); self.view.verticalScrollBar().setValue(self.view.verticalScrollBar().maximum())
