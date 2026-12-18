"""Prepare a separate, reviewable source tree; never execute generated code."""
import json
import shutil
import tempfile
from pathlib import Path
from .candidate_build import snapshot
from .candidate_checks import validate_candidate, sha, regular


def prepare(source, folder, destination, confirmed=False):
    if not confirmed:
        raise ValueError('Требуется подтверждение подготовки кандидата')
    source, folder, destination = map(Path, (source, folder, destination))
    module, original, candidate = validate_candidate(source, folder)
    if not destination.is_dir() or destination.resolve().is_relative_to(source.resolve()):
        raise ValueError('Выберите отдельную папку вне исходного проекта')
    evidence = False
    for p in folder.glob('comparison_*.json'):
        report = json.loads(regular(p, 40000))
        if (report.get('status') == 'review' and report.get('module') == module
                and report.get('original_sha256') == sha(original)
                and report.get('candidate_sha256') == sha(candidate)
                and report.get('baseline_tests', 0) > 0
                and report.get('baseline_tests') == report.get('candidate_tests')):
            evidence = True
    if not evidence:
        raise ValueError('Сначала выполните успешное сравнение в Docker')
    for name in ('BUILD_ALL.bat', 'build_progress.ps1', 'installer.iss', 'run_studio.py'):
        regular(source / name, 1000000)
    target = Path(tempfile.mkdtemp(prefix='NEXUS_candidate_', dir=destination))
    try:
        for directory in ('nexus', 'tests', 'defaults'):
            base = source / directory
            if not base.is_dir(): raise ValueError('Нет папки '+directory)
            for p in base.rglob('*'):
                if p.is_symlink() or getattr(p.lstat(), 'st_file_attributes', 0)&1024:
                    raise ValueError('Ссылки запрещены')
                if p.is_file() and '__pycache__' not in p.parts and p.suffix in {'.py','.json','.txt','.md','.yaml','.yml','.toml','.ico','.png'}:
                    out = target / p.relative_to(source); out.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(p,out)
        for p in source.iterdir():
            if p.is_file() and p.suffix in {'.bat','.ps1','.py','.iss','.txt','.md','.json'}:
                regular(p, 2000000); shutil.copyfile(p,target/p.name)
        (target/'nexus'/module).write_text(candidate,encoding='utf-8')
        (target/'CANDIDATE_REVIEW.json').write_text(json.dumps({'module':module,'original_sha256':sha(original),'candidate_sha256':sha(candidate),'status':'manual_review_required','files':snapshot(target)},indent=2),encoding='utf-8')
    except BaseException:
        shutil.rmtree(target,ignore_errors=True); raise
    return target
