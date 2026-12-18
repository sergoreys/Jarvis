import io,json
from nexus.teacher_engine import approve
from nexus.json_import import import_files
from nexus.sft import pairs
from nexus.reason_stream import consume

def test_manual_sources(tmp_path):
    root=tmp_path/'data'; root.mkdir()
    assert approve(root,[('Первый вопрос','Ответ')],True,manual=True)==1
    f=tmp_path/'input.jsonl'; f.write_text(json.dumps({'question':'Второй вопрос','answer':'Другой ответ'},ensure_ascii=False),encoding='utf8')
    import_files(root,[f],folder_name='manual_examples')
    assert len(pairs(root))==2
    assert all('alice' not in str(p.relative_to(root)) for p in root.rglob('*'))

def test_reason_stream():
    rows=[{'message':{'thinking':'analysis'}},{'message':{'content':'answer'},'done':True}]
    seen=[]
    assert consume(io.BytesIO(('\n'.join(map(json.dumps,rows))+'\n').encode()),seen.append)=='answer'
    assert seen==['analysis']
