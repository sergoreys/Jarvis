"""Bounded diagnostics and reusable NVIDIA monitoring."""
import os, shutil, subprocess, time
from pathlib import Path

class NvidiaMonitor:
    def __init__(self):
        self.nv=None; self.handle=None; self.retry_at=0
    def close(self):
        if self.nv is not None:
            try: self.nv.nvmlShutdown()
            except Exception: pass
        self.nv=None; self.handle=None
    def sample(self):
        if time.monotonic()<self.retry_at: return None
        try:
            if self.nv is None:
                import pynvml as nv
                nv.nvmlInit(); self.nv=nv
                self.handle=nv.nvmlDeviceGetHandleByIndex(0)
            n=self.nv; h=self.handle; m=n.nvmlDeviceGetMemoryInfo(h)
            return n.nvmlDeviceGetUtilizationRates(h).gpu,m.used,m.total,n.nvmlDeviceGetTemperature(h,n.NVML_TEMPERATURE_GPU)
        except Exception:
            self.close(); self.retry_at=time.monotonic()+30; return None

def model_directory():
    value=os.environ.get('OLLAMA_MODELS')
    if not value and os.name=='nt':
        try:
            import winreg
            for hive,key in [(winreg.HKEY_CURRENT_USER,'Environment'),(winreg.HKEY_LOCAL_MACHINE,r'SYSTEM\CurrentControlSet\Control\Session Manager\Environment')]:
                try:
                    with winreg.OpenKey(hive,key) as k: value=winreg.QueryValueEx(k,'OLLAMA_MODELS')[0]
                    if value: break
                except OSError: pass
        except ImportError: pass
    return Path(os.path.expandvars(value)).expanduser() if value else Path.home()/'.ollama'/'models'

def report():
    from .local_teacher import request
    folder=model_directory(); parent=folder
    while not parent.exists() and parent.parent!=parent: parent=parent.parent
    lines=[f'Предполагаемый каталог Ollama: {folder}',f'Свободно: {shutil.disk_usage(parent).free/1e9:.2f} ГБ']
    for exe in ('ollama','docker','winget','dotnet'):
        lines.append(f'{exe}: '+(shutil.which(exe) or 'не найден в PATH'))
    try:
        lines.append('Ollama API: '+str(request('version',timeout=3).get('version','доступен')))
        lines.append('Установлено моделей: '+str(len(request('tags',timeout=3).get('models',[]))))
        lines.append('Загружено в память: '+str(len(request('ps',timeout=3).get('models',[]))))
    except Exception as exc: lines.append('Ollama API недоступен: '+str(exc))
    return '\n'.join(lines)

def install_ollama():
    if os.name!='nt': raise RuntimeError('Установка через Winget доступна только в Windows')
    exe=shutil.which('winget')
    if not exe: raise RuntimeError('Winget не найден; используйте официальный сайт Ollama')
    result=subprocess.run([exe,'install','--id','Ollama.Ollama','--exact','--source','winget'],capture_output=True,timeout=900)
    if result.returncode: raise RuntimeError(f'Winget завершился с кодом {result.returncode}')
    return 'Winget завершил установку. Запустите Ollama и проверьте API в диагностике.'
