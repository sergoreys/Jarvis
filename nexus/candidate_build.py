"""Explicitly approved local build of a reviewed, separate source tree."""
import hashlib
import json
import os
import subprocess
from pathlib import Path


def snapshot(root):
    root = Path(root)
    if not root.is_dir() or root.is_symlink():
        raise ValueError('Недопустимая папка кандидата')
    result = {}
    for p in root.rglob('*'):
        if p.is_symlink() or getattr(p.lstat(), 'st_file_attributes', 0) & 1024:
            raise ValueError('Ссылки запрещены')
        if p.is_file() and p.name != 'CANDIDATE_REVIEW.json':
            result[p.relative_to(root).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return result


def build(root, confirmed=False, runner=None):
    if not confirmed:
        raise ValueError('Требуется ручная проверка всего проекта и подтверждение сборки')
    root = Path(root).resolve()
    if not root.name.startswith('NEXUS_candidate_'):
        raise ValueError('Выберите отдельную подготовленную папку кандидата')
    review = json.loads((root/'CANDIDATE_REVIEW.json').read_text(encoding='utf-8'))
    if review.get('status') != 'manual_review_required' or not review.get('files') or snapshot(root) != review['files']:
        raise ValueError('Состав кандидата изменён или отсутствует новый манифест. Подготовьте его заново.')
    if runner is None:
        if os.name != 'nt':
            raise ValueError('Сборка установщика доступна только в Windows')
        runner = subprocess.run
    log = root/'candidate_build.log'
    exe = root/'release'/'JARVIS_AI_Studio_Setup.exe'
    with log.open('w', encoding='utf-8') as out:
        result = runner(['powershell.exe','-NoProfile','-ExecutionPolicy','Bypass','-File',str(root/'build_progress.ps1'),'-Mode','Smart','-NeuralVoice'], cwd=root, stdout=out, stderr=subprocess.STDOUT, check=False)
    if result.returncode or not exe.is_file() or not exe.stat().st_size:
        raise RuntimeError('Сборка не завершена: '+str(log))
    return exe
