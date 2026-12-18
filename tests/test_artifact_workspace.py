import tempfile, unittest
from pathlib import Path
from nexus.artifact_workspace import create, command
class ArtifactTests(unittest.TestCase):
    def test_word(self):
        from docx import Document
        with tempfile.TemporaryDirectory() as d:
            p=create(d,'word',{'title':'Отчёт','paragraphs':['Текст']})
            self.assertEqual(Document(p).paragraphs[1].text,'Текст')
    def test_excel_literal(self):
        from openpyxl import load_workbook
        with tempfile.TemporaryDirectory() as d:
            p=create(d,'excel',{'rows':[['=1+1',42]]})
            w=load_workbook(p); self.assertEqual(w.active['A2'].data_type,'s'); self.assertEqual(w.active['B2'].value,42); w.close()
    def test_pdf(self):
        with tempfile.TemporaryDirectory() as d:
            p=create(d,'pdf',{'title':'Отчёт','paragraphs':['Текст']}); self.assertTrue(p.read_bytes().startswith(b'%PDF'))
    def test_invalid(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):create(d,'excel',{'rows':[[{}]]})
            self.assertIsNone(command(d,'привет','model',None))
    def test_command(self):
        with tempfile.TemporaryDirectory() as d:
            out=command(d,'Создай Word: отчёт','model',lambda *a:{'message':{'content':'{"title":"Test","paragraphs":["OK"]}'}})
            self.assertIn('Файл создан',out); self.assertEqual(len(list((Path(d)/'artifacts').glob('*.docx'))),1)
