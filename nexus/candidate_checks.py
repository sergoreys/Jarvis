"""Review-only candidate comparison against explicit user-selected tests in existing Docker sandbox."""
import ast
import hashlib
import json
import re
import tempfile
from pathlib import Path
from .self_evolution import PROTECTED_MODULES
from .stability import atomic_json

def regular(path,maximum):
    path=Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size>maximum or getattr(path.lstat(),'st_file_attributes',0)&1024:
        raise ValueError('Недопустимый файл: '+path.name)
    return path.read_text(encoding='utf-8-sig')

def sha(text):return hashlib.sha256(text.encode()).hexdigest()

def validate_candidate(source,folder):
    source,folder=Path(source),Path(folder)
    for p in (source,source/'nexus',folder):
        if not p.is_dir() or p.is_symlink() or getattr(p.lstat(),'st_file_attributes',0)&1024:raise ValueError('Недопустимая папка')
    manifest=json.loads(regular(folder/'manifest.json',8192))
    module=manifest.get('module','')
    if not isinstance(module,str) or not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*\.py',module) or module in PROTECTED_MODULES or module=='__init__.py':
        raise ValueError('Защищённый или недопустимый модуль')
    original=regular(source/'nexus'/module,24000)
    candidate=regular(folder/(module+'.candidate.txt'),24000)
    if manifest.get('original_sha256')!=sha(original) or manifest.get('candidate_sha256')!=sha(candidate):
        raise ValueError('Исходник или кандидат изменился после формирования предложения')
    ast.parse(original); ast.parse(candidate)
    if original==candidate:raise ValueError('Изменений нет')
    return module,original,candidate

def test_count(report):
    if not report.startswith('Код завершения: 0\n'):return 0
    m=re.search(r'^Ran (\d+) tests? in ',report,re.M)
    return int(m[1]) if m else 0

def compare(source,folder,testfile,confirmed=False,runner=None):
    if not confirmed:raise ValueError('Требуется подтверждение изолированного запуска выбранного теста и кандидата')
    module,original,candidate=validate_candidate(source,folder)
    test=regular(testfile,12000); ast.parse(test)
    if runner is None:
        from .engineering import check_project
        runner=check_project
    results=[]
    for body in (original,candidate):
        with tempfile.TemporaryDirectory(prefix='nexus-candidate-') as tmp:
            root=Path(tmp); package=root/'nexus'; package.mkdir()
            (package/'__init__.py').write_text('',encoding='utf-8')
            (package/module).write_text(body,encoding='utf-8')
            (root/'test_candidate.py').write_text(test,encoding='utf-8')
            # check_project snapshots only these explicitly selected files.
            results.append(runner(root,'Python',90))
    counts=list(map(test_count,results))
    accepted=counts[0]>0 and counts[0]==counts[1]
    report={'module':module,'original_sha256':sha(original),'candidate_sha256':sha(candidate),'test_sha256':sha(test),
            'baseline_tests':counts[0],'candidate_tests':counts[1],'status':'review' if accepted else 'not_passed',
            'baseline':results[0][:16000],'candidate':results[1][:16000]}
    # Unique file prevents overwriting earlier test evidence.
    import uuid
    atomic_json(Path(folder)/('comparison_'+uuid.uuid4().hex+'.json'),report)
    return ('Сравнение прошло; требуется ручная проверка' if accepted else 'Сравнение не прошло; кандидат не рекомендован')+'\nБазовая версия:\n'+results[0]+'\nКандидат:\n'+results[1]+'\nИсходники не изменены.'
