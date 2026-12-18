"""Manage local Ollama through its API and Windows package manager."""
import json, os, shutil, subprocess
from urllib.request import Request, build_opener, ProxyHandler
from .local_teacher import request

def inventory():
    return [(x['name'],int(x.get('size',0))) for x in request('tags').get('models',[]) if isinstance(x.get('name'),str)]

def remove_model(name):
    if name not in dict(inventory()): raise ValueError('Модель не найдена')
    if any(name in (x.get('name'),x.get('model')) for x in request('ps').get('models',[])):
        raise RuntimeError('Сначала выгрузите модель из памяти и остановите другие приложения Ollama')
    req=Request('http://127.0.0.1:11434/api/delete',data=json.dumps({'model':name}).encode(),headers={'Content-Type':'application/json'},method='DELETE')
    with build_opener(ProxyHandler({})).open(req,timeout=30) as response:
        response.read(65536)
    if name in dict(inventory()): raise RuntimeError('Удаление не подтверждено')
    return 'Модель удалена: '+name+' (общие слои других моделей сохраняются).'

def uninstall():
    if os.name!='nt': raise RuntimeError('Удаление приложения поддерживается только в Windows')
    exe=shutil.which('winget')
    if not exe: raise RuntimeError('Winget недоступен. Используйте Параметры Windows → Приложения → Установленные приложения → Ollama.')
    result=subprocess.run([exe,'uninstall','--id','Ollama.Ollama','--exact','--source','winget'],capture_output=True,timeout=300)
    if result.returncode: raise RuntimeError('Winget не подтвердил удаление. Используйте список установленных приложений Windows. Код: '+str(result.returncode))
    return 'Winget завершил удаление приложения. Остаточные модели и пользовательские данные автоматически не удаляются.'
