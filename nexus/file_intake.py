"""Bounded, non-executing file inspection."""
from pathlib import Path
import zipfile, struct

def inspect_file(path):
    p=Path(path); ext=p.suffix.lower()
    if p.stat().st_size>100*1024*1024: raise ValueError('Файл больше 100 МБ')
    if ext in ('.pdf','.docx','.xlsx','.txt','.md'):
        from .knowledge import read_document
        body=read_document(p)
        if not body.strip(): raise ValueError('Текст не найден. Для скана требуется OCR страниц.')
    elif ext in ('.png','.jpg','.jpeg','.webp','.bmp','.tiff'):
        from PIL import Image
        import pytesseract
        with Image.open(p) as im:
            if im.width*im.height>30_000_000: raise ValueError('Слишком большое изображение')
            body=pytesseract.image_to_string(im,lang='rus+eng',timeout=60)
        if not body.strip(): raise ValueError('Текст на изображении не найден')
    elif ext in ('.exe','.dll'):
        with p.open('rb') as f:
            h=f.read(64)
            if len(h)<64 or h[:2]!=b'MZ': raise ValueError('Не найден заголовок PE')
            f.seek(struct.unpack_from('<I',h,60)[0]); pe=f.read(24)
        if len(pe)<24 or pe[:4]!=b'PE\0\0': raise ValueError('Некорректный PE')
        machine=struct.unpack_from('<H',pe,4)[0]
        body=f'Исполняемый файл Windows PE; архитектура: { {0x8664:"x64",0x14c:"x86",0xaa64:"ARM64"}.get(machine,hex(machine))}. Размер: {p.stat().st_size} байт. Файл не запускался.'
    elif ext=='.zip':
        with zipfile.ZipFile(p) as z: body='Содержимое архива (без распаковки):\n'+'\n'.join(x.filename for x in z.infolist()[:2000])
    elif ext=='.pptx':
        from pptx import Presentation
        body='\n'.join(f'Слайд {i}: '+ '\n'.join(s.text for s in slide.shapes if s.has_text_frame) for i,slide in enumerate(Presentation(p).slides,1))
    elif ext in ('.py','.cs','.cpp','.c','.h','.js','.ts','.sql','.json','.xml','.html','.csv','.ini','.log','.yaml','.yml'):
        body=p.read_bytes()[:2_000_000].decode('utf-8-sig',errors='replace')
    else: raise ValueError('Формат пока не поддерживается: '+ext)
    return f'Файл: {p.name}\nФормат: {ext}\n\n'+body[:2_000_000]
