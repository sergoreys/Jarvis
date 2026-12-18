"""Display only reasoning explicitly emitted by the local model."""
import json
from urllib.request import Request, build_opener, ProxyHandler

def consume(response, progress):
    chunks=[]; total=0; shown=0
    while True:
        line=response.readline(262145)
        if not line:raise RuntimeError('Поток Ollama прерван')
        if len(line)>262144:raise ValueError('Слишком длинный пакет')
        row=json.loads(line)
        if row.get('error'):raise RuntimeError(row['error'])
        msg=row.get('message',{})
        thought=msg.get('thinking','')
        if isinstance(thought,str) and thought and shown<16000:
            part=thought[:16000-shown]; progress(part); shown+=len(part)
        token=msg.get('content','')
        if isinstance(token,str):
            total+=len(token)
            if total>32000:raise ValueError('Ответ слишком длинный')
            chunks.append(token)
        if row.get('done'):return ''.join(chunks)

def generate(payload,progress):
    req=Request('http://127.0.0.1:11434/api/chat',data=json.dumps(dict(payload,stream=True)).encode(),headers={'Content-Type':'application/json'})
    progress('Генерация ответа. Рассуждения отображаются, если модель их передаёт.\n')
    with build_opener(ProxyHandler({})).open(req,timeout=180) as response:return consume(response,progress)
