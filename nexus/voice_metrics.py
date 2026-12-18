"""Measure observed software milestones, not acoustic latency."""
import time

class VoiceTiming:
    def __init__(self, clock=time.monotonic):
        self.clock=clock; self.start=clock(); self.first=None
    def playback(self):
        if self.first is None:self.first=self.clock()-self.start
    def report(self):
        first='нет' if self.first is None else f'{self.first:.2f} с'
        return f'До передачи первого аудиоблока: {first}; цикл: {self.clock()-self.start:.2f} с'
