"""Bounded editable slide generation."""
def validate_slides(slides):
    if not isinstance(slides,list) or not 1<=len(slides)<=20: raise ValueError('Требуется от 1 до 20 слайдов')
    for s in slides:
        if not isinstance(s,dict) or not isinstance(s.get('title'),str) or not 1<=len(s['title'])<=100: raise ValueError('Некорректный заголовок слайда')
        b=s.get('bullets')
        if not isinstance(b,list) or not 1<=len(b)<=5 or any(not isinstance(x,str) or not 1<=len(x)<=140 or '\n' in x for x in b): raise ValueError('Некорректный текст слайда')
    return slides

def render(path,title,slides):
    from pptx import Presentation
    from pptx.util import Inches, Pt
    from pptx.dml.color import RGBColor
    p=Presentation(); p.slide_width=Inches(13.333); p.slide_height=Inches(7.5)
    for i,s in enumerate([{'title':title,'bullets':[]}]+slides):
        slide=p.slides.add_slide(p.slide_layouts[6]); slide.background.fill.solid(); slide.background.fill.fore_color.rgb=RGBColor(245,248,252)
        for x,y,w,h,txt,size,color in [(0.8,0.65,11.7,1.5,s['title'],30,(0,100,155)),(0.8,7.0,11.7,0.3,f'JARVIS AI Studio  |  {i+1}',12,(80,100,120))]:
            f=slide.shapes.add_textbox(Inches(x),Inches(y),Inches(w),Inches(h)).text_frame; f.word_wrap=True; f.text=txt; f.paragraphs[0].font.size=Pt(size); f.paragraphs[0].font.color.rgb=RGBColor(*color)
        for j,b in enumerate(s['bullets']):
            f=slide.shapes.add_textbox(Inches(1),Inches(2+j*.88),Inches(11.3),Inches(.85)).text_frame; f.word_wrap=True; f.text='• '+b; f.paragraphs[0].font.size=Pt(20)
    p.save(path)
