from pathlib import Path
import shutil

def import_text(source, directory):
    source, directory = Path(source), Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    if not source.is_file():
        raise OSError('Источник не является доступным обычным файлом')
    with source.open('rb') as inp:
        for i in range(10000):
            target = directory / (source.name if i == 0 else f'{source.stem}_{i}{source.suffix}')
            try:
                out = target.open('xb')
            except FileExistsError:
                continue
            try:
                with out:
                    shutil.copyfileobj(inp, out)
            except BaseException:
                target.unlink(missing_ok=True)
                raise
            return target
    raise OSError('Слишком много файлов с одинаковым именем')
