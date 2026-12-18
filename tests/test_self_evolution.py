import tempfile, unittest, json
from pathlib import Path
from nexus.self_evolution import lesson, proposal

class EvolutionTests(unittest.TestCase):
    def test_lesson(self):
        with tempfile.TemporaryDirectory() as d:
            calls=[]
            def request(endpoint,payload,timeout):
                calls.append(payload['model']); return {'message':{'content':f'Ответ {len(calls)}'}}
            lesson(d,'математика','student','teacher',request,rounds=2)
            self.assertEqual(calls,['student','teacher','student']*2)
            p=next((Path(d)/'teacher_review').glob('*.json'))
            self.assertEqual(len(json.loads(p.read_text())),2)
    def test_proposal(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'nexus';p.mkdir(); f=p/'demo.py';f.write_text('x=1\n')
            proposal(d,d,'demo.py','change','student',lambda *a:{'message':{'content':'x=2\n'}})
            self.assertEqual(f.read_text(),'x=1\n')
            self.assertEqual(len(list(Path(d).glob('self_proposals/*/changes.diff'))),1)
    def test_same_model(self):
        with self.assertRaises(ValueError): lesson('.', 'topic','same','same',None)
