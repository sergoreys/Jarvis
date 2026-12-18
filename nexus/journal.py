import re
from datetime import datetime

def classify(message):
    s=message.lower()
    if any(x in s for x in ('ошиб','недоступ','429','timeout','пропущен','пауза','прерван','повтор','предупрежден','не подтвержд','не установлен','не скачан','не удалось','останов','отклонен','недостаточно')): return 'warning'
    if any(x in s for x in ('сохранён','сохранено','сохранены','добавлен','готово','завершён','завершено','скачана и подтверждена')): return 'success'
    return 'info'

from html import escape

def render_event(event,light=False):
    stamp,kind,message=event
    color,label={'warning':('#e8b75b','Предупреждение'),'success':('#49d6a0','Успешно'),'info':('#80afff','Информация')}[kind]
    if light:color={"warning":"#946000","success":"#187653","info":"#215fa8"}[kind]
    foreground="#243247" if light else "#e7edf7"
    return f'<p style="color:{color}"><b>{escape(stamp)} · {label}</b><br><span style="color:{foreground}">{escape(message)}</span></p>'
