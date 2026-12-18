import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock
from nexus.evolution_center import run_session,load_review,approve_review,history,audit_source
from nexus.cancellation import Cancelled
from nexus.cloud_teachers import agent
from nexus.self_evolution import proposal

class EvolutionCenterTests(unittest.TestCase):
    def session(self,root,verdict='pass',stop=None):
        student=iter(['План','Вопрос?','Сопоставленный ответ'])
        return run_session(root,'Тема',('student',lambda p:next(student)),
            [('teacher',lambda p:'Ответ'),('teacher2',lambda p:'Другой ответ')],
            ('reviewer',lambda p:json.dumps({'verdict':verdict,'reason':'Пояснение'})),1,stop)
    def test_review_and_approval(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); self.session(root)
            path=next((root/'teacher_review').glob('*.json'))
            rows,digest=load_review(root,path)
            self.assertEqual(len(rows),1)
            with self.assertRaises(ValueError):approve_review(root,root/'data',path,digest)
            with self.assertRaises(ValueError):approve_review(root,root/'data',path,'bad',True)
            self.assertEqual(approve_review(root,root/'data',path,digest,True),1)
            self.assertFalse(path.exists())
            self.assertIn('complete',history(root))
    def test_failed_review(self):
        with tempfile.TemporaryDirectory() as d:
            self.session(d,'revise')
            self.assertFalse(list((Path(d)/'teacher_review').glob('*.json')))
    def test_stop(self):
        with tempfile.TemporaryDirectory() as d:
            stop=threading.Event(); stop.set()
            with self.assertRaises(Cancelled): self.session(d,stop=stop)
            self.assertIn('interrupted',history(d))
    def test_distinct_reviewer(self):
        with self.assertRaises(ValueError):run_session('.', 'topic',('same',None),[('teacher',None)],('same',None))
    def test_protected(self):
        with self.assertRaises(ValueError): proposal('.','.','guardrails.py','task','model',None)
    def test_audit(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); (root/'nexus').mkdir()
            (root/'nexus'/'a.py').write_text('x=1')
            self.assertIn('Модулей: 1',audit_source(root))
    def test_cloud_consent(self):
        with self.assertRaises(ValueError):agent('openai','test')
    def test_cloud_call(self):
        opener=MagicMock()
        opener.open.return_value.__enter__.return_value.read.return_value=b'{"choices":[{"message":{"content":"OK"}}]}'
        with patch.dict('os.environ',{'OPENAI_API_KEY':'fake-key'}), patch('nexus.cloud_teachers.build_opener',return_value=opener):
            name,fn=agent('openai','test',consent=True)
            self.assertEqual(fn('topic'),'OK')
            req=opener.open.call_args.args[0]
            self.assertEqual(req.full_url,'https://api.openai.com/v1/chat/completions')
            self.assertFalse(json.loads(req.data)['store'])

    def test_practice_never_queues(self):
        with tempfile.TemporaryDirectory() as d:
            answers=iter(['План','Вопрос?','Ответ','Итог','{"verdict":"pass","reason":"OK"}'])
            a=('ollama/a',lambda p:next(answers))
            result=run_session(d,'Тема',a,[a],a,1,practice=True)
            self.assertIn('Независимой оценки нет',result)
            self.assertFalse(list((Path(d)/'teacher_review').glob('*.json')))
