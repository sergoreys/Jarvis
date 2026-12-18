import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch,MagicMock
from nexus.adapter_data import export_reviewed,read_dataset
from nexus.adapter_train import encode_rows,verdict,train_adapter
from nexus.candidate_checks import compare,validate_candidate
from nexus.self_evolution import proposal
from nexus.cloud_teachers import agent
from nexus.evolution_center import suggest_roles

class AdapterTests(unittest.TestCase):
    def test_export_only_approved(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); folder=root/'teacher_approved'; folder.mkdir()
            rows='\n\n'.join(f'Пользователь: Вопрос {i}\nАссистент: Ответ {i}' for i in range(10))
            (folder/'approved.txt').write_text(rows,encoding='utf-8')
            (root/'pending.txt').write_text('Пользователь: Секрет\nАссистент: Ответ',encoding='utf-8')
            out=root/'data.json'
            with self.assertRaises(ValueError):export_reviewed(root,out)
            export_reviewed(root,out,True)
            tr,va,digest=read_dataset(out)
            self.assertEqual(len(tr)+len(va),10)
            self.assertFalse(set(q for q,a in tr)&set(q for q,a in va))
            self.assertNotIn('Секрет',out.read_text(encoding='utf-8'))
            self.assertEqual(len(digest),64)
            with self.assertRaises(FileExistsError):export_reviewed(root,out,True)
    def test_conflict_exclusion(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); folder=root/'teacher_approved'; folder.mkdir()
            rows='\n\n'.join(f'Пользователь: Q{i}\nАссистент: A{i}' for i in range(7))
            (folder/'a.txt').write_text(rows+'\n\nПользователь: Q1\nАссистент: Другой ответ',encoding='utf-8')
            out=root/'x.json'; export_reviewed(root,out,True)
            self.assertEqual(json.loads(out.read_text(encoding='utf-8'))['conflicts_excluded'],1)
            tr,va,_=read_dataset(out); self.assertNotIn('Q1',[q for q,a in tr+va])
    def test_encode_masks_prompt(self):
        class Tokenizer:
            eos_token_id=9
            def encode(self,text,add_special_tokens):return [1,2] if add_special_tokens else [3,4]
        self.assertEqual(encode_rows(Tokenizer(),[('q','a')],10),[([1,2,3,4,9],[-100,-100,3,4,9])])
        self.assertEqual(encode_rows(Tokenizer(),[('q','a')],4),[])
    def test_gate(self):
        self.assertTrue(verdict(2.0,1.9)); self.assertFalse(verdict(2,2)); self.assertFalse(verdict(2,float('nan')))
    def test_confirmation(self):
        with self.assertRaises(ValueError):train_adapter('x','y','z')

class CandidateTests(unittest.TestCase):
    def prepare(self,root):
        p=root/'nexus';p.mkdir();(p/'demo.py').write_text('x=1\n')
        proposal(root,root,'demo.py','change','model',lambda *a:{'message':{'content':'x=2\n'}})
        folder=next((root/'self_proposals').iterdir())
        test=root/'test.py';test.write_text('import unittest\n')
        return folder,test
    def test_compare(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); folder,test=self.prepare(root); captured=[]
            def run(tmp,profile,timeout):
                captured.append(Path(tmp,'nexus','demo.py').read_text())
                return 'Код завершения: 0\nRan 1 test in 0.001s\nOK'
            self.assertIn('прошло',compare(root,folder,test,True,run))
            self.assertEqual(captured,['x=1\n','x=2'])
            self.assertEqual((root/'nexus'/'demo.py').read_text(),'x=1\n')
    def test_modified_candidate(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);folder,test=self.prepare(root)
            (folder/'demo.py.candidate.txt').write_text('x=7')
            with self.assertRaises(ValueError):validate_candidate(root,folder)
    def test_no_tests(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);folder,test=self.prepare(root)
            self.assertIn('не прошло',compare(root,folder,test,True,lambda *a:'Код завершения: 0\nRan 0 tests in 0.1s'))
    def test_consent(self):
        with self.assertRaises(ValueError):compare('.','.','x',False)

class ProviderTests(unittest.TestCase):
    def test_new_providers(self):
        opener=MagicMock()
        opener.open.return_value.__enter__.return_value.read.return_value=b'{"choices":[{"message":{"content":"OK"}}]}'
        env={'GIGACHAT_ACCESS_TOKEN':'fake','YANDEX_AI_API_KEY':'fake','YANDEX_AI_FOLDER_ID':'folder'}
        with patch.dict('os.environ',env),patch('nexus.cloud_teachers.build_opener',return_value=opener):
            for provider,url in [('gigachat','https://api.giga.chat/v1/chat/completions'),('yandex','https://ai.api.cloud.yandex.net/v1/chat/completions')]:
                _,fn=agent(provider,'model',consent=True);self.assertEqual(fn('topic'),'OK')
                req=opener.open.call_args.args[0];self.assertEqual(req.full_url,url)
                if provider=='yandex':self.assertEqual(json.loads(req.data)['model'],'gpt://folder/model')
    def test_no_consent(self):
        for p in ('gigachat','yandex'):
            with self.assertRaises(ValueError):agent(p,'model')
    def test_role_selection(self):
        self.assertEqual(suggest_roles([('a',100),('b',200),('c',300)],4*2**30,0,'b'),('ollama/b','ollama/a','ollama/c'))
        self.assertEqual(suggest_roles([('a',100)],4*2**30,0),('ollama/a',)*3)
        with self.assertRaises(ValueError):suggest_roles([],4*2**30,0)

class DownloadPauseTests(unittest.TestCase):
    def test_retry_persists(self):
        from nexus.task_queue import DownloadQueue
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'queue.json'; q=DownloadQueue(path=p)
            q.add('a'); q.add('b');self.assertEqual(q.start(),'a:latest')
            q.retry_active(); q=DownloadQueue(path=p)
            self.assertTrue(q.paused);self.assertIsNone(q.start())
            q.resume(); self.assertEqual(q.start(),'a:latest'); q.finish()
            self.assertEqual(q.start(),'b:latest')
