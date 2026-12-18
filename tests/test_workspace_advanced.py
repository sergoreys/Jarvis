import tempfile, unittest
from nexus.artifact_workspace import create
class AdvancedTests(unittest.TestCase):
    def test_slides(self):
        from pptx import Presentation
        with tempfile.TemporaryDirectory() as d:
            p=create(d,'powerpoint',{'title':'Тест','slides':[{'title':'Итоги','bullets':['Данные']}]}); self.assertEqual(len(Presentation(p).slides),2)
    def test_calc_chart(self):
        from openpyxl import load_workbook
        with tempfile.TemporaryDirectory() as d:
            p=create(d,'excel',{'rows':[['Товар','Цена'],['A',None]],'calculations':[{'row':1,'col':1,'expression':'2*150'}],'chart':True}); w=load_workbook(p); self.assertEqual(w.active['B3'].value,300); self.assertEqual(len(w.active._charts),1); w.close()
    def test_reject(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError): create(d,'excel',{'rows':[[None]],'calculations':[{'row':0,'col':0,'expression':'open("x")'}]})
            with self.assertRaises(ValueError): create(d,'powerpoint',{'slides':[]})
