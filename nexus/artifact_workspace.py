"""Bounded local artifact generation, without executing model code."""
import json
import re
import uuid
from pathlib import Path

PATTERN = re.compile(r'^создай\s+(word|excel|pdf|powerpoint|pptx)\s*:\s*(.+)$', re.I | re.S)

def create(root, fmt, spec):
    if fmt not in ('word','excel','pdf','powerpoint') or not isinstance(spec,dict):
        raise ValueError('Некорректный формат документа')
    title=spec.get('title','Документ')
    if not isinstance(title,str) or len(title)>200: raise ValueError('Некорректный заголовок')
    rows=spec.get('rows',[]); paragraphs=spec.get('paragraphs',[])
    if not isinstance(rows,list) or len(rows)>500 or not isinstance(paragraphs,list) or len(paragraphs)>100: raise ValueError('Превышен лимит документа')
    if any(not isinstance(p,str) or len(p)>4000 for p in paragraphs): raise ValueError('Некорректный текст')
    for row in rows:
        if not isinstance(row,list) or not 1<=len(row)<=30: raise ValueError('Некорректная строка')
        for cell in row:
            if type(cell) not in (str,int,float,bool,type(None)) or len(str(cell))>1000: raise ValueError('Некорректная ячейка')
            if type(cell) in (int,float) and not __import__('math').isfinite(cell): raise ValueError('Некорректное число')
    if fmt=='excel':
        from .workspace_calculations import prepare_rows
        rows=prepare_rows(rows,spec.get('calculations',[]))
    if fmt=='powerpoint':
        from .workspace_slides import validate_slides
        slides=validate_slides(spec.get('slides',[]))
    folder=Path(root)/'artifacts'; folder.mkdir(parents=True,exist_ok=True)
    path=folder/(uuid.uuid4().hex+{'word':'.docx','excel':'.xlsx','pdf':'.pdf','powerpoint':'.pptx'}[fmt])
    try:
        if fmt=='word':
            from docx import Document
            doc=Document(); doc.add_heading(title,0)
            for p in paragraphs: doc.add_paragraph(p)
            if rows:
                table=doc.add_table(rows=0,cols=max(map(len,rows))); table.style='Table Grid'
                for row in rows:
                    for c,v in zip(table.add_row().cells,row): c.text='' if v is None else str(v)
            doc.save(path)
        elif fmt=='excel':
            from openpyxl import Workbook
            from openpyxl.styles import Font
            wb=Workbook(); ws=wb.active; ws.title='Данные'; ws.append([title]); ws['A1'].font=Font(bold=True,size=14)
            for row in rows:
                ws.append(row)
                for c in ws[ws.max_row]:
                    if isinstance(c.value,str): c.data_type='s' # never execute model-generated formulas
            ws['A1'].data_type='s'
            ws.freeze_panes='A3'
            if spec.get('chart') is True and len(rows)>=2 and len(rows[0])>=2:
                from openpyxl.chart import BarChart, Reference
                chart=BarChart(); chart.title='Данные'; chart.add_data(Reference(ws,min_col=2,max_col=min(len(rows[0]),6),min_row=2,max_row=ws.max_row),titles_from_data=True); chart.set_categories(Reference(ws,min_col=1,min_row=3,max_row=ws.max_row)); ws.add_chart(chart,'H2')
            wb.save(path)
        elif fmt=='powerpoint':
            from .workspace_slides import render
            render(path,title,slides)
        else:
            from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
            from reportlab.lib.styles import ParagraphStyle
            from reportlab.pdfbase import pdfmetrics
            from reportlab.pdfbase.ttfonts import TTFont
            from xml.sax.saxutils import escape
            import os
            candidates=[Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'/'arial.ttf',Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf')]
            font=next((p for p in candidates if p.is_file()),None)
            if font is None: raise ValueError('Не найден шрифт Arial или DejaVu Sans для PDF')
            pdfmetrics.registerFont(TTFont('NexusText',str(font)))
            style=ParagraphStyle('Body',fontName='NexusText',fontSize=11,leading=16,wordWrap='CJK')
            heading=ParagraphStyle('Title',parent=style,fontSize=18,leading=23)
            story=[Paragraph(escape(title),heading),Spacer(1,12)]
            for p in paragraphs+[' | '.join('' if v is None else str(v) for v in row) for row in rows]:
                story.extend([Paragraph(escape(p).replace('\n','<br/>'),style),Spacer(1,8)])
            SimpleDocTemplate(str(path)).build(story)
    except Exception:
        path.unlink(missing_ok=True); raise
    return path

def command(root, query, model, request):
    match=PATTERN.fullmatch(query.strip())
    if not match:return None
    fmt,task=match.groups(); fmt=fmt.lower(); fmt="powerpoint" if fmt=="pptx" else fmt
    result=request('chat',{'model':model,'stream':False,'format':'json','keep_alive':0,'messages':[{'role':'system','content':'Создай JSON с title (строка), paragraphs (массив строк), rows (массив массивов простых значений). Для Excel используй rows. Для PowerPoint используй slides: массив объектов title и bullets (массив строк). Для Excel можно указать chart: true (первая строка заголовки, первый столбец категории), calculations: массив объектов row, col (индексы с нуля в rows), expression (арифметика только чисел). Не создавай формулы Excel, код или пути. Не выдумывай исходные данные.'},{'role':'user','content':task}],'options':{'num_ctx':8192,'num_predict':4096}},180)
    raw=result['message']['content']
    if not isinstance(raw,str) or len(raw)>500000:raise ValueError('Некорректный ответ модели')
    path=create(root,fmt,json.loads(raw))
    return f'Файл создан: {path}\n\nСодержимое сформировано моделью; проверьте данные перед использованием.'
