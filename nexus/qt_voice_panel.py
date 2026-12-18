"""Non-modal full-screen voice controls; all widgets updated on the GUI thread."""
from PySide6.QtCore import Qt, QTimer, QRectF
from PySide6.QtGui import QPainter, QColor, QRadialGradient
from PySide6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QWidget, QTextBrowser, QCheckBox
import math

class Orb(QWidget):
    def __init__(self):
        super().__init__(); self.phase=0; self.active=False; self.level=0; self.setMinimumHeight(220)
    def paintEvent(self,event):
        p=QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing); p.setPen(Qt.PenStyle.NoPen)
        x,y=self.width()/2,self.height()/2; r=min(x,y)*(.65+.12*min(1,self.level/3000))
        for i in range(3):
            radius=r*(1.12+i*.12+(.035*math.sin(self.phase+i) if self.active else 0)); p.setBrush(QColor(0,153,255,25-i*5)); p.drawEllipse(QRectF(x-radius,y-radius,2*radius,2*radius))
        g=QRadialGradient(x-r*.3,y-r*.35,r*1.6); g.setColorAt(0,QColor('#b9edff')); g.setColorAt(.45,QColor('#0099ff')); g.setColorAt(1,QColor('#064b83')); p.setBrush(g); p.drawEllipse(QRectF(x-r,y-r,2*r,2*r))
        p.end()

class VoicePanel(QDialog):
    def __init__(self,window):
        super().__init__(window); self.window=window; self.setWindowTitle('NEXUS Voice'); self.setStyleSheet('QDialog {background:#101827;} QLabel,QCheckBox {color:#eef5ff;} QPushButton {padding:12px;} QTextBrowser {background:#172438;color:#eef5ff;}'); self.setMinimumSize(500,500)
        l=QVBoxLayout(self); l.setContentsMargins(40,24,40,24)
        title=QLabel('NEXUS VOICE'); title.setAlignment(Qt.AlignmentFlag.AlignCenter); title.setStyleSheet('font-size:24px;font-weight:bold;'); l.addWidget(title)
        self.orb=Orb(); l.addWidget(self.orb,2); self.status=QLabel(); self.status.setWordWrap(True); self.status.setAlignment(Qt.AlignmentFlag.AlignCenter); l.addWidget(self.status)
        self.transcript=QTextBrowser(); self.transcript.setOpenLinks(False); l.addWidget(self.transcript,1)
        row=QHBoxLayout(); l.addLayout(row)
        for text,fn in [('Начать',window.start_voice_session),('Остановить',window.stop_voice),('Закрыть',self.close)]:
            b=QPushButton(text); b.clicked.connect(fn); row.addWidget(b)
        captions=QCheckBox('Показывать субтитры'); captions.setChecked(True); captions.toggled.connect(self.transcript.setVisible); l.addWidget(captions)
        self.timer=QTimer(self); self.timer.timeout.connect(self.refresh); self.last=None
    def refresh(self):
        w=self.window; status=w.chat_voice_status.text()
        if self.status.text()!=status:self.status.setText(status)
        active=bool(w.busy & {'Чат','Микрофон','Озвучивание'}); level=w.voice_source.level if w.voice_source else 0
        changed=(active!=self.orb.active or abs(level-self.orb.level)>15)
        self.orb.active=active; self.orb.level=level
        if active or changed:self.orb.phase+=.24; self.orb.update()
        messages=tuple(w.messages[-8:]); partial=w.chat_voice_status.text(); key=(messages,partial)
        if key!=self.last:
            self.last=key; self.transcript.setPlainText('\n\n'.join(f'{a}: {b}' for a,b in messages)+('\n\n'+partial if partial.startswith('Распознаю:') else '')); self.transcript.verticalScrollBar().setValue(self.transcript.verticalScrollBar().maximum())
    def showEvent(self,event):
        super().showEvent(event); self.refresh(); self.timer.start(125)
    def closeEvent(self,event):
        self.timer.stop(); self.window.stop_voice(); super().closeEvent(event)
    def reject(self):
        self.timer.stop(); self.window.stop_voice(); super().reject()
