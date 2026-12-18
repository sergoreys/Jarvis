"""Cooperative wall-clock budget, never interrupts checkpoint writes."""
import math
import time

class CycleBudget:
    def __init__(self, stop, minutes, clock=time.monotonic):
        self.stop=stop
        self.clock=clock
        minutes=float(minutes)
        if not math.isfinite(minutes) or minutes<0:
            raise ValueError('Некорректный лимит времени обучения')
        self.deadline=clock()+minutes*60 if minutes else None
        self.expired=False
    def is_set(self):
        if self.stop is not None and self.stop.is_set(): return True
        if self.deadline is not None and self.clock()>=self.deadline:
            if not self.expired: print('Достигнут лимит времени учебного цикла.')
            self.expired=True
        return self.expired

def budget(stop, config):
    minutes=config.get('training_limit_minutes',0)
    return CycleBudget(stop,minutes) if minutes else stop
