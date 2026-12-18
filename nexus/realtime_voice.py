"""Bounded phrase streaming; playback and generation overlap, microphone stays closed."""
import json, queue, re, threading
from urllib.request import Request, build_opener, ProxyHandler

def stream_chat(payload, stop):
    req=Request('http://127.0.0.1:11434/api/chat',data=json.dumps(dict(payload,stream=True)).encode(),headers={'Content-Type':'application/json'})
    with build_opener(ProxyHandler({})).open(req,timeout=60) as response:
        while not stop.is_set():
            line=response.readline(262145)
            if not line:break
            if len(line)>262144:raise ValueError('Слишком длинный пакет Ollama')
            row=json.loads(line)
            if row.get('error'):raise RuntimeError(row['error'])
            token=row.get('message',{}).get('content','')
            if token:yield token
            if row.get('done'):return
    if not stop.is_set():raise RuntimeError('Поток Ollama прерван')

def phrases(buffer, final=False):
    result=[]
    while buffer:
        match=re.search(r'[.!?…](?=\s)|\n',buffer)
        end=match.end() if match else 0
        if not end and len(buffer)>240:
            end=buffer.rfind(' ',0,240)
            if end<=0:end=240
        if not end:
            if final:result.append(buffer.strip());buffer=''
            break
        result.append(buffer[:end].strip());buffer=buffer[end:]
    return [x for x in result if x],buffer

def speak_stream(tokens, speak, stop):
    pending=queue.Queue(8); errors=[]; done=threading.Event(); chunks=[]; buffer=''; total=0
    def playback():
        try:
            while not stop.is_set():
                try:part=pending.get(timeout=.1)
                except queue.Empty:
                    if done.is_set():return
                    continue
                speak(part,stop)
        except Exception as exc:errors.append(exc);stop.set()
    worker=threading.Thread(target=playback,daemon=True);worker.start()
    def enqueue(part):
        while not stop.is_set():
            try:pending.put(part,timeout=.1);return
            except queue.Full:pass
    try:
        for token in tokens:
            if stop.is_set():break
            chunks.append(token);buffer+=token;total+=len(token)
            if total>32000:raise ValueError('Ответ слишком длинный')
            parts,buffer=phrases(buffer)
            for part in parts:enqueue(part)
        for part in phrases(buffer,True)[0]:enqueue(part)
    except BaseException:
        stop.set();raise
    finally:
        done.set();worker.join()
    if errors:raise errors[0]
    return ''.join(chunks)
