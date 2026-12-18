"""Validate generated artifacts before reporting task success."""
from pathlib import Path
from zipfile import ZipFile

EXT={'word':'.docx','excel':'.xlsx','pdf':'.pdf','powerpoint':'.pptx'}

def verify(root,fmt,result):
    if not isinstance(result,str) or not result.startswith('Файл создан: '):
        raise ValueError('Генератор не подтвердил создание файла')
    path=Path(result.splitlines()[0][len('Файл создан: '):]).resolve()
    if path.parent!=(Path(root)/'artifacts').resolve() or path.suffix!=EXT[fmt] or not path.is_file():
        raise ValueError('Файл отсутствует или находится вне рабочей папки')
    if not 0<path.stat().st_size<=50*1024*1024: raise ValueError('Недопустимый размер файла')
    if fmt=='pdf':
        from pypdf import PdfReader
        if not len(PdfReader(str(path)).pages): raise ValueError('Пустой PDF')
    else:
        with ZipFile(path) as z:
            if len(z.infolist())>10000 or sum(i.file_size for i in z.infolist())>100*1024*1024: raise ValueError('Превышен лимит распаковки')
            if z.testzip() is not None: raise ValueError('Поврежденный архив')
        if fmt=='word':
            from docx import Document
            if not Document(path).paragraphs: raise ValueError('Пустой Word')
        elif fmt=='excel':
            from openpyxl import load_workbook
            wb=load_workbook(path,read_only=True)
            try:
                if not wb.sheetnames: raise ValueError('Пустой Excel')
            finally: wb.close()
        else:
            from pptx import Presentation
            if not len(Presentation(path).slides): raise ValueError('Пустая презентация')
    return path
