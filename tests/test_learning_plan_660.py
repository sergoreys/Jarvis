import unittest,tempfile,json
from pathlib import Path
from nexus.learning_plan import plan,choose
class LearningPlanTest(unittest.TestCase):
    def test_evidence(self):
        with tempfile.TemporaryDirectory() as d:
            def result(p): return {'rows':[{'category':'Логика','question':str(i),'passed':p} for i in range(3)]}
            Path(d,'evaluation.jsonl').write_text(json.dumps({'timestamp':100,'before':result(False),'after':result(True),'accepted':False})+'\n{bad\n',encoding='utf-8')
            rows=plan(d,['Русский'],now=200)
            self.assertEqual(rows[0]['topic'],'Логика'); self.assertEqual(rows[0]['score'],0); self.assertIsNone(rows[1]['score'])
    def test_repeat(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(choose(d,['A','B'],2,False),'A'); self.assertEqual(choose(d,['A','B'],5,False),'B')
