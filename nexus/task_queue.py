"""Bounded UI-owned download queue with atomic restart recovery."""
from collections import deque
import json, os, tempfile
from pathlib import Path
from .local_teacher import normalize_model

class DownloadQueue:
    def __init__(self, limit=12, path=None):
        self.pending=deque(); self.active=None; self.limit=limit; self.paused=False
        self.path=Path(path) if path else None; self.error=''; self.failure=''
        if self.path:
            try:
                data=json.loads(self.path.read_text(encoding='utf-8'))
                self.paused=data.get('paused') is True; self.failure=str(data.get('failure',''))[:1000]
                for name in ([data['active']] if data.get('active') else [])+data['pending']:
                    name=normalize_model(name)
                    if name not in self.pending and len(self.pending)<limit+1:self.pending.append(name)
            except FileNotFoundError:pass
            except (OSError,ValueError,TypeError,KeyError,AttributeError) as exc:self.error=str(exc)
    def save(self):
        if not self.path:return
        tmp=None
        try:
            self.path.parent.mkdir(parents=True,exist_ok=True)
            with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=self.path.parent,delete=False) as f:
                tmp=f.name; json.dump({'active':self.active,'pending':list(self.pending),'paused':self.paused,'failure':self.failure},f); f.flush(); os.fsync(f.fileno())
            os.replace(tmp,self.path); self.error=''
        except OSError as exc:self.error=str(exc)
        finally:
            if tmp and os.path.exists(tmp):
                try:os.unlink(tmp)
                except OSError:pass
    def add(self,name):
        name=normalize_model(name)
        if name==self.active or name in self.pending:return False
        if len(self.pending)>=self.limit:raise ValueError('Очередь загрузок заполнена')
        self.pending.append(name); self.save(); return True
    def start(self):
        if not self.paused and self.active is None and self.pending:
            self.active=self.pending.popleft(); self.failure=''; self.save(); return self.active
    def finish(self):
        self.active=None; self.failure=''; self.save()
    def pause(self):
        self.paused=True; self.save()
    def resume(self):
        self.paused=False; self.save()
    def retry_active(self,reason=''):
        if self.active is not None and self.active not in self.pending:self.pending.appendleft(self.active)
        self.active=None; self.paused=True; self.failure=str(reason)[:1000]; self.save()
    def clear(self):
        self.pending.clear(); self.failure=''
        if self.active is None:self.paused=False
        self.save()
    def blocks_learning(self):
        return self.active is not None or bool(self.pending)
    def summary(self):
        result='\n'.join(([f'Загружается: {self.active}'] if self.active else [])+[f'{i}. {name}' for i,name in enumerate(self.pending,1)]) or 'Очередь пуста'
        return ('Пауза. Нажмите «Продолжить загрузки».\n' if self.paused else '')+result+ ('\nПричина остановки: '+self.failure if self.failure else '')+ ('\nОшибка сохранения очереди: '+self.error if self.error else '')
