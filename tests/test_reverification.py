import tempfile, unittest
from unittest.mock import patch
from nexus.knowledge_store import save,command
from nexus.reverification import target,recheck
class RecheckTests(unittest.TestCase):
    def test_missing(self):
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaises(ValueError): target(root,'перепроверь исследование: bad')
    def test_compare_and_save(self):
        with tempfile.TemporaryDirectory() as root:
            key=save(root,'Найди в интернете Python','старый отчёт')
            q='перепроверь исследование: '+key
            old=target(root,q)
            fresh='новый\n\nВыдержки поиска (полные страницы не проверены):\n[1] https://example.org'
            with patch('nexus.research.research',return_value=fresh) as run:
                result=recheck(root,old,'model',lambda *a:{'message':{'content':'Есть расхождения'}},None)
                self.assertEqual(run.call_args.args[0],'автономное исследование: Python')
            self.assertIn('Есть расхождения',result)
            self.assertIn('сохранено',command(root,'сохрани исследование',[('Вы',q),('NEXUS',result)]))
            self.assertIn('старый отчёт',command(root,'открой исследование:'+key,[]))
    def test_failed(self):
        with patch('nexus.research.research',return_value='Нет источников'):
            self.assertIn('не завершена',recheck(None,('a','тема','старый','дата'),'m',None,None))
