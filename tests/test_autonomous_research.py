import unittest,json
from nexus.research import research,followup_queries,requested
class AutonomousTests(unittest.TestCase):
    def test_multi(self):
        calls=[]
        def req(e,p,t):
            return {'message':{'content':json.dumps({'queries':['вариант один','вариант два']}) if p.get('format') else 'Ответ'}}
        def search(q,n):
            calls.append(q); return [['https://example.org','t','s']]
        out=research('Автономное исследование: тема','a',req,search,fetch_page=lambda u:'text')
        self.assertEqual(calls,['тема','вариант один','вариант два','тема первоисточники официальная документация']); self.assertIn('4/4',out); self.assertEqual(out.count('https://example.org'),1)
    def test_fallback(self):
        def req(e,p,t):
            if p.get('format'): raise RuntimeError()
            return {'message':{'content':'ok'}}
        self.assertIn('2/2',research('Автономное исследование: тема','a',req,lambda q,n:[['https://example.org','t','s']]))
    def test_filter(self):
        self.assertTrue(requested('Автономное исследование: тема'))
        self.assertEqual(followup_queries('тема','a',lambda *a:{'message':{'content':'{"queries":["тема","https://example.org"]}'}},None),[])
