"""Responsive Qt-painted loss dashboard; no additional plotting dependency."""
from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import QPainter,QColor,QPen,QFont,QPainterPath,QLinearGradient
from PySide6.QtWidgets import QWidget, QApplication
from .training_metrics import Metrics

class LossGraph(QWidget):
    def __init__(self,metrics=None):
        super().__init__()
        self.metrics=metrics if metrics is not None else Metrics()
        self.setMinimumHeight(285)
        self.setAccessibleName('График ошибки обучения и проверки')
    def paintEvent(self,event):
        light=QApplication.instance().property("nexus_theme")=="light"
        colors={"#34465e":"#c3d0df","#192333":"#ffffff","#aebed3":"#52647a","#f0f5ff":"#172a43","#223147":"#e7edf5","#f1f5ff":"#172a43","#2c3c51":"#d5deea","#69b7ff":"#215fa8","#55d9aa":"#187653"}
        def color_for(value):return colors.get(value,value) if light else value
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r=QRectF(self.rect()).adjusted(1,1,-1,-1)
        p.setPen(QPen(QColor(color_for('#34465e')),1))
        p.setBrush(QColor(color_for('#192333')));p.drawRoundedRect(r,16,16)
        def label(x,y,w,h,txt,color='#aebed3',size=10,bold=False,align=Qt.AlignmentFlag.AlignLeft):
            f=QFont('Segoe UI',size);f.setBold(bold);p.setFont(f);p.setPen(QColor(color_for(color)))
            p.drawText(QRectF(x,y,w,h),align|Qt.AlignmentFlag.AlignVCenter,txt)
        w,h=self.width(),self.height()
        train,val=self.metrics.series()
        a=train[-1][1] if train else None
        b=self.metrics.evals[-1][2] if self.metrics.evals else None
        fmt=lambda v:'—' if v is None else f'{v:.4f}'
        label(18,9,w-36,26,'Динамика обучения', '#f0f5ff',13,True)
        half=(w-48)/2
        for x,title,value,color in ((18,'Ошибка обучения',a,'#69b7ff'),(30+half,'Ошибка проверки',b,'#55d9aa')):
            p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor(color_for('#223147')));p.drawRoundedRect(QRectF(x,42,half,52),10,10)
            label(x+12,44,half-24,20,title,color,9,True)
            label(x+12,64,half-24,26,fmt(value),'#f1f5ff',15,True)
        left,right,top,bottom=62,w-24,112,h-42
        if not (train or val):
            label(15,top,w-30,bottom-top,'Данные появятся после начала вычислений.', '#aebed3',11,False,Qt.AlignmentFlag.AlignHCenter)
            label(18,h-29,w-36,20,'Меньше ошибка — лучше предсказание. График не оценивает достоверность ответов.',size=8)
            return
        points=train+val
        xmin=min(n for n,v in points);xmax=max(n for n,v in points)
        ymin=min(v for n,v in points);ymax=max(v for n,v in points)
        pad=max((ymax-ymin)*.12,abs(ymax)*.015,.01)
        ymin=max(0,ymin-pad);ymax+=pad
        if ymax<=ymin:ymax=ymin+1
        def pos(n,v):
            x=left+(right-left)*((n-xmin)/max(1,xmax-xmin) if xmax!=xmin else .5)
            y=bottom-(bottom-top)*(v-ymin)/(ymax-ymin)
            return QPointF(x,y)
        for i in range(5):
            y=top+(bottom-top)*i/4
            p.setPen(QPen(QColor(color_for('#2c3c51')),1,Qt.PenStyle.DashLine))
            p.drawLine(QPointF(left,y),QPointF(right,y))
            label(4,y-10,left-12,20,f'{ymax-(ymax-ymin)*i/4:.3g}',size=9,align=Qt.AlignmentFlag.AlignRight)
        ticks=sorted(set(round(xmin+(xmax-xmin)*i/4) for i in range(5)))
        for n in ticks:
            x=pos(n,ymin).x()
            label(x-27,bottom+1,54,18,str(n),size=9,align=Qt.AlignmentFlag.AlignHCenter)
        for series,color,fill in ((train,'#69b7ff',True),(val,'#55d9aa',False)):
            if not series:continue
            coords=[pos(n,v) for n,v in series]
            path=QPainterPath(coords[0])
            for pt in coords[1:]: path.lineTo(pt)
            if fill and len(coords)>1:
                area=QPainterPath(path);area.lineTo(coords[-1].x(),bottom);area.lineTo(coords[0].x(),bottom);area.closeSubpath()
                g=QLinearGradient(0,top,0,bottom);g.setColorAt(0,QColor(75,150,240,72));g.setColorAt(1,QColor(75,150,240,0))
                p.fillPath(area,g)
            pen=QPen(QColor(color_for(color)),2.3);pen.setCapStyle(Qt.PenCapStyle.RoundCap);pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen);p.setBrush(Qt.BrushStyle.NoBrush);p.drawPath(path)
            p.setBrush(QColor(color_for(color)))
            for pt in (coords if len(coords)<=12 else coords[-1:]):p.drawEllipse(pt,3,3)
        label(18,h-23,w-36,17,'Итерации • последние измерения • меньше Loss — лучше предсказание',size=8)

class QualityGraph(QWidget):
    def __init__(self,rows):
        super().__init__();self.rows=rows[-100:];self.setMinimumHeight(250)
        self.setAccessibleName('Доля правильных ответов до и после обучения')
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        light=QApplication.instance().property('nexus_theme')=='light'
        text='#40536c' if light else '#aebed3'; grid='#d5deea' if light else '#34465e'
        blue='#215fa8' if light else '#69b7ff'; green='#187653' if light else '#55d9aa'
        left,right,top,bottom=50,self.width()-20,48,self.height()-40
        p.setPen(QColor(text));p.drawText(QRectF(left,4,right-left,22),Qt.AlignmentFlag.AlignLeft,'Доля правильных ответов (%)')
        for v in (0,25,50,75,100):
            y=bottom-(bottom-top)*v/100;p.setPen(QColor(text));p.drawText(QRectF(2,y-9,left-9,18),Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter,str(v)+'%')
            p.setPen(QPen(QColor(grid),1,Qt.PenStyle.DashLine));p.drawLine(QPointF(left,y),QPointF(right,y))
        if not self.rows:
            p.setPen(QColor(text));p.drawText(QRectF(left,top,right-left,bottom-top),Qt.AlignmentFlag.AlignCenter,'Нет оценок. Запустите проверку модели.')
        for idx,color in ((0,blue),(1,green)):
            p.setPen(QPen(QColor(color),2));prev=None
            for i,(_,a,n,b,m,accepted) in enumerate(self.rows):
                value=a/n if idx==0 and n else (b/m if idx==1 and b is not None and m else None)
                if value is None:prev=None;continue
                x=left+(right-left)*(i/(len(self.rows)-1) if len(self.rows)>1 else .5)
                point=QPointF(x,bottom-(bottom-top)*value)
                if prev is not None:p.drawLine(prev,point)
                p.setBrush(QColor('#d46a6a') if idx==1 and accepted is False else QColor(color));p.drawEllipse(point,3,3);prev=point
        p.setPen(QColor(blue));p.drawText(left,self.height()-18,'Базовая модель')
        p.setPen(QColor(green));p.drawText(left+145,self.height()-18,'Кандидат')
        p.setPen(QColor('#d46a6a'));p.drawText(left+250,self.height()-18,'Отклонён')
        p.setPen(QColor(text));p.drawText(QRectF(left,bottom+1,right-left,17),Qt.AlignmentFlag.AlignRight,'Последние проверки →')

class ResourceGraph(QWidget):
    """Fixed percentage scale, missing GPU measurements remain gaps."""
    def __init__(self,history):
        super().__init__();self.history=history;self.setMinimumHeight(190)
        self.setAccessibleName('История нагрузки процессора, памяти и видеокарты')
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        light=QApplication.instance().property('nexus_theme')=='light'
        bg='#ffffff' if light else '#192333'; grid='#d5deea' if light else '#2c3c51'; text='#40536c' if light else '#aebed3'
        colors=('#176fbd','#13865f','#a56814') if light else ('#69b7ff','#55d9aa','#f1b85e')
        p.setPen(QPen(QColor(grid),1));p.setBrush(QColor(bg));p.drawRoundedRect(QRectF(self.rect()).adjusted(1,1,-1,-1),12,12)
        w,h=self.width(),self.height();left,right,top,bottom=44,w-18,38,h-28
        for i in range(5):
            y=bottom-(bottom-top)*i/4;p.setPen(QPen(QColor(grid),1,Qt.PenStyle.DashLine));p.drawLine(QPointF(left,y),QPointF(right,y))
            p.setPen(QColor(text));p.drawText(QRectF(3,y-9,left-8,18),Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter,f'{i*25}%')
        for idx,(data,color,name) in enumerate(zip(self.history.series(),colors,('CPU','RAM','GPU'))):
            p.setPen(QColor(color));p.drawText(QRectF(left+idx*(right-left)/3,8,(right-left)/3,20),Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter,name)
            p.setPen(QPen(QColor(color),2));prev=None
            for i,v in enumerate(data):
                if v is None:prev=None;continue
                q=QPointF(left+(right-left)*i/max(1,len(data)-1),bottom-(bottom-top)*v/100)
                if prev is not None:p.drawLine(prev,q)
                else:p.drawEllipse(q,2,2)
                prev=q
        p.setPen(QColor(text));p.drawText(QRectF(left,bottom+4,right-left,20),Qt.AlignmentFlag.AlignRight,'Сейчас →')

class SessionGraph(QWidget):
    def __init__(self,rows):
        super().__init__(); self.rows=rows; self.setMinimumHeight(240)
        self.setAccessibleName('Ответы, прошедшие модельную проверку')
    def paintEvent(self,event):
        p=QPainter(self); p.setPen(self.palette().text().color())
        p.drawText(15,22,'Доля ответов, прошедших модельную проверку (%)')
        if not self.rows:
            p.drawText(15,65,'Нет завершённых сеансов с независимой оценкой.'); return
        left=45; top=40; bottom=self.height()-30; width=max(1,self.width()-left-15)
        for v in (0,25,50,75,100):
            y=bottom-(bottom-top)*v/100
            p.setPen(self.palette().text().color()); p.drawText(4,int(y),str(v)); p.setPen(QColor('#64748b')); p.drawLine(QPointF(left,y),QPointF(left+width,y))
        step=width/len(self.rows)
        for i,(passed,total) in enumerate(self.rows):
            h=(bottom-top)*passed/total
            p.fillRect(QRectF(left+i*step+1,bottom-h,max(1,step-2),h),QColor('#3289d6'))
        p.setPen(self.palette().text().color()); p.drawText(left,self.height()-8,f'Последние сеансы: {len(self.rows)}')
