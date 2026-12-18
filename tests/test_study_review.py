import json
from nexus.study_review import sources, review

def search(q,n):return [('https://a.example/x','A',''),('https://b.example/x','B',''),('https://a.example/y','A2','')]
def fetch(url):return (url+' useful material ')*30

def test_sources():
    assert len(sources('q',search=search,fetch=fetch))==2

def test_review_quarantine(tmp_path):
    p=tmp_path/'teacher_review';p.mkdir(); f=p/'dialogue_1.json';f.write_text(json.dumps([dict(question='q',answer='a')]))
    assert review(tmp_path,'test',search=search,fetch=fetch,ask=lambda m:dict(verdict='supported',explanation='test'))==1
    assert f.exists() and json.loads(f.with_suffix('.evidence').read_text())[0]['manual_review_required']
    assert review(tmp_path,'test',search=search,fetch=fetch)==0

def test_duplicate_content():
    assert len(sources('q',search=search,fetch=lambda u:'same '*100))==1
