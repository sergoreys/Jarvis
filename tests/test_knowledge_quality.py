import unittest
from nexus.knowledge_quality import evidence_quality,quality_note
from nexus.research import research
class QualityTests(unittest.TestCase):
    def test_duplicates(self):
        q=evidence_quality([{'url':'https://www.example.org/a','snippet':' A B '},{'url':'https://example.org/b','snippet':'a  b'}])
        self.assertEqual(q['hosts'],1); self.assertEqual(q['distinct_snippets'],1)
        self.assertIn('Недостаточное',quality_note(q))
    def test_retry(self):
        calls=[]
        def search(q,n):
            calls.append(q); return [[f'https://site{len(calls)}.org','t',q]]
        def req(e,p,t): return {'message':{'content':'{"queries":[]}' if p.get('format') else 'ok'}}
        out=research('Автономное исследование: тема','a',req,search)
        self.assertEqual(len(calls),2); self.assertIn('хостов 2',out)
    def test_no_retry_diverse(self):
        calls=[]
        def search(q,n):
            calls.append(q); return [['https://a.org','a','a'],['https://b.org','b','b']]
        def req(e,p,t): return {'message':{'content':'{"queries":[]}' if p.get('format') else 'ok'}}
        research('Автономное исследование: тема','a',req,search)
        self.assertEqual(len(calls),1)
