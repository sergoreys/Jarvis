import sys, shutil, json
from pathlib import Path
# Keep writable data outside a PyInstaller one-file extraction directory.
if getattr(sys, "frozen", False):
    import os
    APP_HOME = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'JARVIS AI Studio'
    old = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'Programs' / 'JARVIS AI Studio'


else:
    APP_HOME = Path(__file__).resolve().parents[1]
APP_HOME.mkdir(parents=True, exist_ok=True)
DATA_DIR = APP_HOME / "data"
CKPT_DIR = APP_HOME / "checkpoints"
DATA_DIR.mkdir(exist_ok=True)
CKPT_DIR.mkdir(exist_ok=True)
CONFIG_PATH = APP_HOME / "config.json"
if not CONFIG_PATH.exists():
    bundled = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1])) / "config.json"
    if bundled.exists():
        shutil.copy2(bundled, CONFIG_PATH)
    else: CONFIG_PATH.write_text("{}",encoding="utf-8")

if getattr(sys, "frozen", False):
    bundled_voice = Path(sys._MEIPASS) / "voice_models"
    if bundled_voice.is_dir():
        for model_dir in bundled_voice.iterdir():
            target = APP_HOME / "voice_models" / model_dir.name
            if model_dir.is_dir() and not target.exists():
                shutil.copytree(model_dir, target)


class Redirect:
    def __init__(self, q): self.q = q
    def write(self, s):
        if s.strip(): self.q.put(("log", s.rstrip()))
    def flush(self): pass


import torch
from .model import create_model
from .tokenizer import CharTokenizer, restore
class ModelSession:
    def load_model(self):
        if self.model is not None: return True
        from .intelligence_profiles import slot
        folder = slot(CKPT_DIR, load_config().get("intelligence_level",0))
        ck = folder / "latest.pt"; tp = folder / "tokenizer.json"
        if not ck.exists():
            raise ValueError("Сначала обучите модель.")
        state = torch.load(ck, map_location="cpu", weights_only=True)
        cfg = state["config"]
        self.tokenizer = restore(state["chars"]) if "chars" in state else CharTokenizer.load(tp)
        from nexus.resources import apply
        device = apply(load_config())
        model = create_model(self.tokenizer.vocab_size, cfg).to(device)
        model.load_state_dict(state["model"]); model.eval()
        if str(device)=="cpu" and load_config().get("native_int4",False) and cfg.get("model_arch")=="transformer_v2":
            from .native_optimization import int4_cpu
            model=int4_cpu(model)
        elif str(device)=="cpu" and load_config().get("native_int8",False) and cfg.get("model_arch")=="transformer_v2":
            from .native_optimization import int8_cpu
            model=int8_cpu(model)
        self.model = model
        return True



from functools import lru_cache

@lru_cache(maxsize=1)
def _config_defaults():
    import os
    defaults=dict(device='auto',web_mode='auto',cpu_threads=max(1,(os.cpu_count() or 1)//2),gpu_memory_percent=70,ram_limit_gb=8,adaptive_batch=True,adaptive_lr=True,early_stopping=True,flash_attention=True,compile_model=False,adaptive_resources=True)
    from .profiles import profile, architecture
    defaults.update(dict(seed=1337,max_iters=300,eval_interval=50,eval_iters=5,learning_rate=.0003,dropout=.1))
    defaults.update(architecture()); defaults.update(profile())
    return defaults

@lru_cache(maxsize=4)
def _read_config(path, stamp):
    return json.loads(Path(path).read_text(encoding='utf-8'))

def load_config():
    from copy import deepcopy
    defaults=deepcopy(_config_defaults())
    try:
        st=CONFIG_PATH.stat()
        defaults.update(deepcopy(_read_config(str(CONFIG_PATH),(st.st_mtime_ns,st.st_size,st.st_ino))))
    except FileNotFoundError:pass
    return defaults


def checkpoint_config(path):
    """Read metadata without allocating full CPU checkpoint tensors."""
    try:
        state=torch.load(path,map_location='meta',weights_only=True,mmap=True)
    except (RuntimeError,ValueError):
        state=torch.load(path,map_location='meta',weights_only=True)
    config=state['config']
    if not isinstance(config,dict):raise ValueError('Некорректная конфигурация checkpoint')
    return dict(config)
