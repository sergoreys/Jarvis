import unittest,json
from unittest.mock import patch
from nexus.semantic_evaluation import judge
class Semantic(unittest.TestCase):
 def row(self,answer='Имя объекта',category='Объяснение'):
    return dict(question='Что такое переменная?',expected='Имя, связанное с объектом',answer=answer,category=category,passed=False,reason='Не совпало')
 @patch('nexus.local_teacher.request')
 def test_paraphrase(self,request):
    request.return_value={'message':{'content':json.dumps({'verdict':'correct','reason':'Смысл совпадает'})}}
    self.assertEqual(judge(self.row(),'qwen',4)[0],'correct')
 @patch('nexus.local_teacher.request')
 def test_strict(self,request):
    self.assertEqual(judge(self.row('24','Математика'),'qwen',4)[0],'incorrect'); request.assert_not_called()
 @patch('nexus.local_teacher.request')
 def test_invalid(self,request):
    request.return_value={'message':{'content':'yes'}}; self.assertEqual(judge(self.row(),'qwen',4)[0],'uncertain')
