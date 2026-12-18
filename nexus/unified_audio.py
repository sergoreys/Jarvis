"""Bounded session microphone, calibration and diagnostics. No claim of AEC."""
import array, math, queue, threading, statistics, time

class SessionInput:
    def __init__(self, device=None):
        self.device=device; self.audio=queue.Queue(100); self.level=0.; self.dropped=0; self.stream=None; self.lock=threading.Lock()
    def callback(self,data,*args):
        raw=bytes(data); samples=array.array('h',raw)
        self.level=math.sqrt(sum(x*x for x in samples)/max(1,len(samples)))
        try:self.audio.put_nowait(raw)
        except queue.Full:
            self.dropped+=1
            try:self.audio.get_nowait()
            except queue.Empty:pass
            try:self.audio.put_nowait(raw)
            except queue.Full:pass
    def open(self):
        import sounddevice as sd
        with self.lock:
            if self.stream is None:
                s=sd.RawInputStream(device=self.device,samplerate=16000,channels=1,dtype='int16',blocksize=1600,callback=self.callback)
                try:s.start()
                except BaseException:s.close();raise
                self.stream=s
    def clear(self):
        while True:
            try:self.audio.get_nowait()
            except queue.Empty:return
    def close(self):
        with self.lock:
            s,self.stream=self.stream,None
            if s is not None:
                try:s.stop()
                finally:
                    try:s.close()
                    finally:self.clear();self.level=0
            else:self.clear();self.level=0

def calibrated_threshold(levels):
    if not levels:raise ValueError('Нет аудиоданных')
    return max(100,min(3000,round(statistics.median(levels)*3+80)))

def calibrate(device=None):
    source=SessionInput(device); levels=[]
    try:
        source.open(); deadline=time.monotonic()+3
        while time.monotonic()<deadline:
            try:source.audio.get(timeout=.2);levels.append(source.level)
            except queue.Empty:pass
        return calibrated_threshold(levels)
    finally:source.close()

def diagnostics(cfg):
    import importlib.util, shutil
    lines=[f'{name}: '+('установлен' if importlib.util.find_spec(name) else 'не установлен') for name in ('sounddevice','faster_whisper','silero_vad','piper','vosk')]
    try:
        import sounddevice as sd
        for kind,key in [('input','voice_input_device'),('output','voice_output_device')]:
            try:lines.append(f'{kind}: '+str(sd.query_devices(cfg.get(key),kind)['name']))
            except Exception as exc:lines.append(f'{kind}: {exc}')
    except ImportError:pass
    lines.append('Piper CLI: '+str(shutil.which('piper') or cfg.get('piper_exe') or 'не найден'))
    lines.append('AEC: не реализовано; перебивание только с наушниками')
    return '\n'.join(lines)
