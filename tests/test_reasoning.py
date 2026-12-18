import unittest,json
from nexus.reasoning import plan_answer
class ReasoningTests(unittest.TestCase):
    def test_bounded_calculation(self):
        calls=[]
        def req(endpoint,payload,timeout):
            calls.append(payload)
            return {'message':{'content':[json.dumps({'steps':['a']*8,'calculations':['2+3','__import__("os")','4*5','6+7']}),'draft','final'][len(calls)-1]}}
        self.assertEqual(plan_answer('task','model',req),'final')
        data=json.loads(calls[1]['messages'][-2]['content'])
        self.assertEqual(len(data['steps']),5)
        self.assertEqual([x['result'] for x in data['calculations']],['5','20'])
    def test_invalid_plan(self):
        answers=iter(['not json','draft',''])
        self.assertEqual(plan_answer('task','model',lambda *a:{'message':{'content':next(answers)}}),'draft')
