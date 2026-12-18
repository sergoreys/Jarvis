"""Optional local OCR, bounded input and execution time."""
from pathlib import Path

def image_text(path):
    from PIL import Image, ImageOps
    import pytesseract
    p=Path(path)
    if not p.is_file() or p.stat().st_size>20*1024*1024: raise ValueError('Изображение недоступно или больше 20 МБ')
    with Image.open(p) as im:
        if im.width*im.height>30_000_000 or getattr(im,'n_frames',1)!=1: raise ValueError('Недопустимый размер или число кадров')
        im=ImageOps.exif_transpose(im).convert('RGB'); im.thumbnail((3000,3000))
        try: text=pytesseract.image_to_string(im,lang='rus+eng',timeout=30)
        except pytesseract.TesseractNotFoundError as e: raise ValueError('Установите Tesseract OCR и добавьте его в PATH, языки rus и eng') from e
    if not text.strip(): raise ValueError('OCR не обнаружил текст')
    return text[:10000]
