"""Optional offline neural speech backends; imports are deferred."""
import array, math, queue, threading, time, subprocess, tempfile, wave
from pathlib import Path
from .voice import Endpoint, spoken_text

WHISPER_MODELS=('tiny','base','small','medium','large-v3')
_lock=threading.Lock()
_cached=(None,None)

def whisper_model(name, root, download=False, device="cpu"):
    global _cached
    if name not in WHISPER_MODELS: raise ValueError('Неизвестная модель Whisper')
    from faster_whisper import WhisperModel
    if device=="auto":
        try:
            import ctranslate2
            device="cuda" if ctranslate2.get_cuda_device_count()>0 else "cpu"
        except Exception:device="cpu"
    key=(name,str(root),device)
    with _lock:
        if _cached[0]!=key:
            _cached=(key,WhisperModel(name,device=device,compute_type='float16' if device=='cuda' else 'int8',download_root=str(root),local_files_only=not download))
        return _cached[1]

def listen_whisper(name, root, silence=1.2, stop=None, status=lambda x:None, threshold=350, neural_vad=False, device=None, initial_pcm=b'', noise_gate=False, source=None, compute="cpu", language=None):
    import sounddevice as sd
    import numpy as np
    from collections import deque
    from .neural_vad import detector
    gate=detector(neural_vad,status)
    from .acoustic import NoiseGate
    cleaner=NoiseGate(threshold) if noise_gate else None
    try:model=whisper_model(name,root,device=compute)
    except Exception:
        if compute!="auto":raise
        status("CUDA недоступна, переход на CPU");model=whisper_model(name,root)
    q=source.audio if source else queue.Queue(100); pre=deque(maxlen=5); chunks=[]
    endpoint=Endpoint(silence,30,90); start=time.monotonic()
    if initial_pcm:
        chunks.append(initial_pcm); endpoint.update(0,True)
    def callback(data,*args):
        try:q.put_nowait(bytes(data))
        except queue.Full:pass
    status('Слушаю…')
    from contextlib import nullcontext
    if source:source.open()
    with (nullcontext() if source else sd.RawInputStream(device=device,samplerate=16000,channels=1,dtype='int16',blocksize=1600,callback=callback)):
        while not (stop and stop.is_set()):
            try: chunk=q.get(timeout=.2)
            except queue.Empty:
                if endpoint.update(time.monotonic()-start,False):break
                continue
            if cleaner is not None: chunk=cleaner.process(chunk)
            samples=array.array('h',chunk); voiced=math.sqrt(sum(x*x for x in samples)/max(1,len(samples)))>=threshold
            if gate is not None: voiced=gate.feed(chunk)
            if endpoint.started is None:
                pre.append(chunk)
                if voiced: chunks.extend(pre); status('Говорите…')
            else: chunks.append(chunk)
            if endpoint.update(time.monotonic()-start,voiced):break
    if not chunks or (stop and stop.is_set()):return ''
    status('Распознаю Whisper…')
    segments,_=model.transcribe(np.frombuffer(b''.join(chunks),dtype='<i2').astype('float32')/32768,beam_size=1,vad_filter=True,language=language)
    result=[]
    for segment in segments:
        if stop and stop.is_set():return ''
        result.append(segment.text)
    return ' '.join(result).strip()

# In-process Piper avoids requiring a separately installed executable.
_piper_lock=threading.Lock()
_piper_cache=(None,None)

def bundled_piper():
    import importlib.util
    return importlib.util.find_spec('piper') is not None

def piper_voice(model):
    global _piper_cache
    from piper import PiperVoice
    key=(str(model.resolve()),model.stat().st_mtime_ns,Path(str(model)+'.json').stat().st_mtime_ns)
    if _piper_cache[0]!=key:
        _piper_cache=(key,PiperVoice.load(str(model)))
    return _piper_cache[1]

def speak_bundled(text,model,cfg,stop,on_audio):
    import sounddevice as sd
    from piper import SynthesisConfig
    rate=int(cfg.get('voice_rate',175))
    with _piper_lock:
        if stop and stop.is_set():return
        voice=piper_voice(model)
        with sd.RawOutputStream(device=cfg.get('voice_output_device'),samplerate=voice.config.sample_rate,channels=1,dtype='int16') as stream:
            try:
                for chunk in voice.synthesize(spoken_text(text),syn_config=SynthesisConfig(length_scale=175/max(80,min(300,rate)))):
                    data=chunk.audio_int16_bytes
                    for offset in range(0,len(data),2048):
                        if stop and stop.is_set():return
                        if on_audio is not None:on_audio()
                        stream.write(data[offset:offset+2048])
            finally:
                if stop and stop.is_set():stream.abort()

def speak_config(text,cfg,stop=None,on_audio=None):
    from .voice import speak
    rate=int(cfg.get('voice_rate',175))
    if cfg.get('voice_tts_backend')!='piper':return speak(text,cfg.get('tts_voice'),stop,rate)
    import sounddevice as sd
    import numpy as np
    import shutil
    exe=Path(cfg.get('piper_exe') or shutil.which('piper') or ''); model=Path(cfg.get('piper_model',''))
    if not model.is_file() or not Path(str(model)+'.json').is_file():raise ValueError('Укажите модель ONNX с файлом JSON')
    if not cfg.get('piper_exe') and bundled_piper():return speak_bundled(text,model,cfg,stop,on_audio)
    if not exe.is_file():raise ValueError('Piper не установлен')
    if stop and stop.is_set():return
    with tempfile.TemporaryDirectory() as tmp:
        out=Path(tmp)/'speech.wav'; inp=Path(tmp)/'text.txt'; inp.write_text(spoken_text(text),encoding='utf-8')
        with inp.open('rb') as source, (Path(tmp)/'error.log').open('wb') as err:
            p=subprocess.Popen([str(exe.resolve()),'--model',str(model.resolve()),'--output_file',str(out),'--length_scale',str(175/max(80,min(300,rate)))],stdin=source,stdout=err,stderr=err)
            deadline=time.monotonic()+120
            try:
                while p.poll() is None:
                    if stop and stop.is_set():return
                    if time.monotonic()>deadline:raise TimeoutError('Piper: тайм-аут')
                    time.sleep(.05)
                if p.returncode:raise RuntimeError('Piper завершился с ошибкой')
            finally:
                if p.poll() is None:p.kill(); p.wait()
        with wave.open(str(out),'rb') as w:
            if w.getsampwidth()!=2:raise ValueError('Piper: ожидается PCM16')
            with sd.RawOutputStream(device=cfg.get('voice_output_device'),samplerate=w.getframerate(),channels=w.getnchannels(),dtype='int16') as stream:
                while not (stop and stop.is_set()):
                    data=w.readframes(1024)
                    if not data:break
                    if on_audio is not None:on_audio()
                    stream.write(data)
                if stop and stop.is_set():stream.abort()
