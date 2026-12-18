"""Explicitly approved, bounded Docker checks; never run project code on host."""
import json, shutil, subprocess, tempfile, uuid
from pathlib import Path
from .developer_studio import import_sources, validate

PROFILES = {
    'Python': ('python:3.12-slim', ['python','-m','unittest','discover','-v']),
    'C++': ('gcc:14', ['g++','-std=c++17','-fsyntax-only','main.cpp']),
    'C#': ('mcr.microsoft.com/dotnet/sdk:8.0', ['dotnet','build','--nologo','--artifacts-path','/tmp/artifacts','-p:RestoreSources=/tmp','-p:NuGetAudit=false']),
    'C': ('gcc:14', ['gcc','-std=c17','-fsyntax-only','main.c']),
}

def check_project(source, profile, timeout=90):
    if profile not in PROFILES or not 1 <= timeout <= 300: raise ValueError('Недопустимый профиль или лимит')
    docker=shutil.which('docker')
    if not docker: raise RuntimeError('Docker не найден. Установите Docker Desktop в режиме Linux containers. Запуск на хосте запрещён.')
    files,errors=validate(import_sources(source))
    if errors: return 'Ошибки синтаксиса:\n'+'\n'.join(errors)
    image,command=PROFILES[profile]
    if profile=='C#':
        projects=[n for n in files if n.endswith('.csproj')]
        if len(projects)!=1: return 'Требуется ровно один файл .csproj для автономной сборки.'
        command=[*command,projects[0]]
    name='nexus-check-'+uuid.uuid4().hex
    with tempfile.TemporaryDirectory(prefix='nexus-check-') as tmp:
        for path,body in files.items():
            p=Path(tmp)/path; p.parent.mkdir(parents=True,exist_ok=True); p.write_text(body,encoding='utf-8')
        args=[docker,'run','--rm','--pull=never','--name',name,'--network=none','--read-only','--cap-drop=ALL','--security-opt=no-new-privileges','--memory=768m','--memory-swap=768m','--cpus=1','--pids-limit=64','--user=65534:65534','--tmpfs','/tmp:rw,nosuid,nodev,size=128m','--env','HOME=/tmp','--env','DOTNET_CLI_HOME=/tmp','--env','DOTNET_SKIP_FIRST_TIME_EXPERIENCE=1','--env','PYTHONDONTWRITEBYTECODE=1','--mount',f'type=bind,source={tmp},target=/src,readonly','--workdir','/src',image,*command]
        try:
            with tempfile.TemporaryFile() as output:
                result=subprocess.run(args,stdout=output,stderr=subprocess.STDOUT,timeout=timeout,check=False)
                output.seek(0,2); size=output.tell(); output.seek(max(0,size-16000)); log=output.read().decode('utf-8','replace')
            status='Код завершения: '+str(result.returncode)
            if profile=='Python' and 'Ran 0 tests' in log: status+='; тесты не найдены'
            return status+'\n'+log
        except subprocess.TimeoutExpired:
            return 'Превышен лимит времени. Проверка не завершена.'
        finally:
            try: subprocess.run([docker,'rm','-f',name],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=10,check=False)
            except (OSError,subprocess.TimeoutExpired): pass
