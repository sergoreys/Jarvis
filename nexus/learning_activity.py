"""Observable autonomous work: no inferred learning from a timer or search."""
import json
import time
from pathlib import Path

OPERATIONS={'Сбор знаний','Алиса','Диалог учителя','Проверка учителя','Обучение','Оценка'}

def stamp(path):
    try:
        s=Path(path).stat()
        return (s.st_size,s.st_mtime_ns,s.st_ino)
    except FileNotFoundError:
        return None
    except OSError:
        return "unavailable"

def duration(seconds):
    seconds=max(0,int(seconds))
    h,r=divmod(seconds,3600); m,s=divmod(r,60)
    return f'{h:02d}:{m:02d}:{s:02d}'

def load_last(path):
    try:
        value=json.loads(Path(path).read_text(encoding='utf-8'))
        return (str(value.get('timestamp',''))+' • '+str(value['summary']))[:1500]
    except (OSError,ValueError,TypeError,KeyError):return 'Пока нет подтверждённого результата обучения.'

class Activity:
    def __init__(self,clock=time.monotonic):
        self.clock=clock; self.operation=None; self.started=0; self.last=0; self.phase=''
        self.done=0; self.total=0; self.checkpoint=None; self.before=None
    def begin(self,operation,checkpoint=None):
        self.operation=operation; self.started=self.last=self.clock(); self.phase=operation
        self.done=self.total=0; self.checkpoint=Path(checkpoint) if checkpoint else None
        self.before=stamp(self.checkpoint) if self.checkpoint else None
    def event(self,phase=None,done=None,total=None):
        if not self.operation:return
        self.last=self.clock()
        if phase:self.phase=str(phase)[:250]
        if done is not None:self.done=max(0,int(done))
        if total is not None:self.total=max(0,int(total))
    def live(self):
        if not self.operation:return ''
        now=self.clock()
        steps=f' • шаги {self.done}/{self.total}' if self.total else ''
        age=now-self.last
        return (f'{self.phase}{steps} • длительность {duration(now-self.started)}\n'
                f'Последнее сообщение {int(age)} с назад'+
                (' — новых данных нет; возможна долгая операция или ожидание' if age>=30 else ''))
    def finish(self,ok,value):
        if self.operation!='Обучение':
            self.operation=None; return None
        after=stamp(self.checkpoint) if self.checkpoint else None
        known=after!='unavailable' and self.before!='unavailable'
        changed=known and after is not None and after!=self.before
        label=('Контрольная точка latest.pt обновлена' if changed else 'Контрольная точка latest.pt НЕ обновлена') if known else 'Не удалось проверить файл latest.pt'
        steps=f'Шагов: {self.done}/{self.total}' if self.total else 'Шаги не подтверждены'
        summary=f'{label}. {steps}. {value}'
        if not ok:summary='Ошибка: '+summary
        result=dict(summary=summary[:1500],steps=self.done,total=self.total,checkpoint_updated=changed,checkpoint_verified=known,
                    worker_ok=bool(ok),elapsed=round(self.clock()-self.started,1),timestamp=time.strftime('%Y-%m-%d %H:%M:%S'))
        self.operation=None
        return result

def persist(path,result):
    from .stability import atomic_json
    atomic_json(Path(path),result)
