import unittest
from nexus.research import research,requested
class ResearchTests(unittest.TestCase):
    def test_explicit(self):
        self.assertTrue(requested('Найди в интернете цены'))
        self.assertFalse(requested('Мой личный адрес'))
    def test_review(self):
        calls=[]
        def req(endpoint,payload,timeout):
            calls.append(payload['model']); return {'message':{'content':'Ответ [1]'}}
        def search(q,n):
            self.assertEqual(q,'тема'); return [['https://example.org','Title','Snippet'],['file:///secret','bad','bad']]
        out=research('Найди в интернете тема','a',req,search,'b')
        self.assertEqual(calls,['a','b']); self.assertIn('https://example.org',out); self.assertNotIn('file:',out)
    def test_no_sources(self):
        self.assertIn('не предоставил',research('Найди в интернете тема','a',None,lambda q,n:[]))
    def test_review_failure(self):
        def req(e,p,t):
            if p['model']=='b': raise RuntimeError()
            return {'message':{'content':'Черновик'}}
        out=research('Найди в интернете тема','a',req,lambda q,n:[['https://example.org','t','s']],'b')
        self.assertIn('Черновик',out); self.assertIn('не удалась',out)
