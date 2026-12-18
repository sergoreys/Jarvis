import sys
from pathlib import Path
import PyInstaller.__main__
root = Path(__file__).resolve().parent
args = ['--noconfirm','--windowed','--onedir','--name','JARVIS AI Studio', '--collect-all','torch','--collect-all','vosk','--collect-all','sounddevice','--collect-all','_sounddevice_data','--collect-submodules','pyttsx3','--hidden-import','pynvml','--hidden-import','PySide6.QtWidgets','--hidden-import','pyttsx3.drivers.sapi5','--add-data',str(root/'defaults'/'config.json')+';.']
if '--clean' in sys.argv: args.append('--clean')
args += ['--exclude-module','tkinter','--exclude-module','nexus.gui','--exclude-module','PySide6.QtWebEngineCore','--exclude-module','PySide6.QtWebEngineWidgets','--exclude-module','PySide6.QtPdf','--exclude-module','PySide6.QtPdfWidgets']
# Model downloads remain writable and optional; include existing models if requested.
if '--with-voice' in sys.argv and (root/'voice_models').is_dir():
    args += ['--add-data',str(root/'voice_models')+';voice_models']
import importlib.util
for optional in ("faiss","flash_attn","playwright"):
    if importlib.util.find_spec(optional): args += ["--collect-all",optional]
if '--neural-voice' in sys.argv:
    for module in ('faster_whisper','ctranslate2','silero_vad','piper','onnxruntime','av','huggingface_hub','tokenizers'):
        args += ['--collect-all',module]
    for distribution in ('faster-whisper','piper-tts','silero-vad','huggingface-hub'):
        args += ['--copy-metadata',distribution]
PyInstaller.__main__.run(args+[str(root/'run_studio.py')])
