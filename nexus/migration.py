"""Non-destructive migration from the old per-user installation."""
import shutil, os, tempfile
from pathlib import Path

def migrate(old, new):
    old, new = Path(old), Path(new)
    if old.resolve() == new.resolve(): return
    new.mkdir(parents=True, exist_ok=True)
    for name in ('data','checkpoints','voice_models','config.json','autonomous.json','auto_train.json','knowledge.sqlite3','learning_history.jsonl','teacher_review','backups'):
        src, dst = old/name, new/name
        if not src.exists() or dst.exists(): continue
        if name == 'knowledge.sqlite3':
            import sqlite3
            from contextlib import closing
            with tempfile.TemporaryDirectory(dir=new) as tmp:
                target=Path(tmp)/name
                with closing(sqlite3.connect(src.as_uri()+'?mode=ro',uri=True)) as a, closing(sqlite3.connect(target)) as b: a.backup(b)
                os.replace(target,dst)
        else:
            with tempfile.TemporaryDirectory(dir=new) as tmp:
                target=Path(tmp)/name
                if src.is_dir(): shutil.copytree(src,target)
                else: shutil.copy2(src,target)
                os.replace(target,dst)
