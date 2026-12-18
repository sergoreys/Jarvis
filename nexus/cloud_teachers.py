"""Opt-in fixed HTTPS teacher endpoints; no automatic retries or key persistence."""
import json
import os
import re
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError, URLError
from .cancellation import network_call
from .evolution_center import clean

PROVIDERS={
    'openai':('https://api.openai.com/v1/chat/completions','OPENAI_API_KEY'),
    'deepseek':('https://api.deepseek.com/chat/completions','DEEPSEEK_API_KEY'),
    'gemini':('https://generativelanguage.googleapis.com/v1beta/openai/chat/completions','GEMINI_API_KEY'),
    'gigachat':('https://api.giga.chat/v1/chat/completions','GIGACHAT_ACCESS_TOKEN'),
    'yandex':('https://ai.api.cloud.yandex.net/v1/chat/completions','YANDEX_AI_API_KEY'),
    'claude':('https://api.anthropic.com/v1/messages','ANTHROPIC_API_KEY'),
}
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None

def agent(provider,model,stop=None,consent=False):
    if not consent: raise ValueError('Требуется разрешение на передачу учебных запросов облачному сервису')
    if provider not in PROVIDERS or not re.fullmatch(r'[A-Za-z0-9._:/-]{1,160}',model):
        raise ValueError('Неизвестный провайдер или модель')
    url,env=PROVIDERS[provider]
    key=os.environ.get(env,'').strip()
    if not key or '\n' in key or '\r' in key: raise ValueError('Настройте переменную '+env)
    folder=None
    if provider=='yandex':
        folder=os.environ.get('YANDEX_AI_FOLDER_ID','').strip()
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,128}',folder): raise ValueError('Настройте YANDEX_AI_FOLDER_ID')
        if model.startswith('gpt://') or not re.fullmatch(r'[A-Za-z0-9._/-]{1,120}',model): raise ValueError('Укажите короткое имя модели Yandex без gpt://')
    def ask(prompt):
        clean(prompt,24000)
        headers={'Content-Type':'application/json'}
        data={'model':model,'messages':[{'role':'user','content':prompt}]}
        if provider=='claude':
            headers.update({'x-api-key':key,'anthropic-version':'2023-06-01'}); data['max_tokens']=768
        else:
            headers['Authorization']='Bearer '+key
            if provider=='yandex':
                headers['x-folder-id']=folder; data['model']='gpt://'+folder+'/'+model
            data['max_completion_tokens' if provider in ('openai','yandex') else 'max_tokens']=768
            data['stream']=False
            if provider=='openai':data['store']=False
        def call():
            try:
                with build_opener(NoRedirect()).open(Request(url,data=json.dumps(data).encode(),headers=headers),timeout=60) as response:
                    raw=response.read(1_000_001)
                if len(raw)>1_000_000: raise ValueError('Ответ слишком большой')
                result=json.loads(raw)
                if provider=='claude':
                    body='\n'.join(x['text'] for x in result['content'] if x.get('type')=='text')
                else: body=result['choices'][0]['message']['content']
                return clean(body,6000)
            except HTTPError as e: raise RuntimeError(f'{provider}: HTTP {e.code}; проверьте доступ, модель и лимиты') from None
            except (URLError,KeyError,IndexError,TypeError,ValueError,OSError): raise RuntimeError(f'{provider}: не удалось получить корректный ответ') from None
        return network_call(call,stop,75)
    return provider+'/'+model,ask
