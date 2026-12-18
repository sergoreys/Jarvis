"""Bounded, read-only timing of the Qt scheduler; no model execution."""
from collections import deque
import math

class TickMetrics:
    def __init__(self, capacity=120):
        self.samples=deque(maxlen=max(1,min(3600,int(capacity))))
    def add(self, seconds):
        if math.isfinite(seconds) and seconds>=0:
            self.samples.append(seconds*1000)
    def report(self):
        if not self.samples:return 'Пока нет измерений. Подождите несколько секунд.'
        values=sorted(self.samples); n=len(values)
        p95=values[math.ceil(n*.95)-1]
        return (f'Последние {n} обновлений интерфейса\nСреднее: {sum(values)/n:.1f} мс\n'
                f'95-й процентиль: {p95:.1f} мс\nМаксимум: {values[-1]:.1f} мс\n'
                f'Дольше 100 мс: {sum(x>100 for x in values)}\n'
                'Измеряется обработчик таймера, не скорость генерации ИИ и не полная задержка интерфейса.')
