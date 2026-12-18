"""Opt-in headset interruption; amplitude gate, not acoustic echo cancellation."""
import array
import math
import threading
import time

class SpeechGate:
    def __init__(self, threshold=700, blocks=4):
        self.threshold=max(100,int(threshold)); self.blocks=max(2,int(blocks)); self.count=0
    def feed(self, data):
        samples=array.array('h',data)
        rms=math.sqrt(sum(x*x for x in samples)/max(1,len(samples)))
        self.count=self.count+1 if rms>=self.threshold else 0
        return self.count>=self.blocks

class InterruptionCapture:
    """Bounded PCM16 pre-roll and post-trigger recording, 16 kHz mono."""
    def __init__(self, gate, blocks=4):
        from collections import deque
        self.gate=gate; self.pre=deque(maxlen=10); self.chunks=[]; self.count=0; self.blocks=blocks; self.triggered=False
    def feed(self,data):
        if self.triggered:
            if len(self.chunks)<300:self.chunks.append(data)
            return False
        self.pre.append(data)
        self.count=self.count+1 if self.gate.feed(data) else 0
        if self.count>=self.blocks:
            self.triggered=True; self.chunks=list(self.pre); return True
        return False
    def pcm(self):return b''.join(self.chunks)

def headset_turn(run, stop, interrupted, status, threshold=700, enabled=False, device=None, neural=False, captured=None, noise_gate=False, source=None):
    start=time.monotonic()
    if not enabled:
        try:return run()
        finally:
            if source:source.clear()
    import queue
    import sounddevice as sd
    from .neural_vad import detector
    gate=detector(neural,status) or SpeechGate(threshold,2)
    from .acoustic import NoiseGate
    cleaner=NoiseGate(threshold) if noise_gate else None
    capture=InterruptionCapture(gate,3); audio=source.audio if source else queue.Queue(100); finished=threading.Event()
    armed=time.monotonic()+.5
    def callback(data, frames, timing, flags):
        try:audio.put_nowait(bytes(data))
        except queue.Full:pass
    def consume():
        while not finished.is_set():
            try:data=audio.get(timeout=.1)
            except queue.Empty:continue
            if time.monotonic()<armed:continue
            if stop.is_set() and not interrupted.is_set():continue
            try:
                if capture.feed(cleaner.process(data) if cleaner is not None else data):interrupted.set(); stop.set()
            except Exception as exc:
                status('Детектор перебивания: '+str(exc));return
    try:
        stream=None
        if source:source.open();source.clear()
        else:
            stream=sd.RawInputStream(device=device,samplerate=16000,channels=1,dtype='int16',blocksize=1600,callback=callback)
            stream.start()
    except Exception as exc:
        if 'stream' in locals() and stream:stream.close()
        status('Перебивание недоступно: '+str(exc)); return run()
    worker=threading.Thread(target=consume);worker.start()
    try:
        status('Режим наушников: можно перебить ответ голосом.')
        return run()
    finally:
        try:
            if interrupted.is_set():time.sleep(.7)
            if stream:stream.stop()
        finally:
            finished.set();worker.join()
            if stream:stream.close()
        if interrupted.is_set() and captured is not None:captured.append(capture.pcm())
        status('Ответ остановлен голосом.' if interrupted.is_set() else f'Голосовой цикл: {time.monotonic()-start:.1f} с')
