import tempfile, unittest
from pathlib import Path
from nexus.document_chat import extract,select
class DocumentChatTests(unittest.TestCase):
    def test_text_selection(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a.txt';p.write_text('договор '*1000+'\nналог ставка',encoding='utf8')
            parts=extract(p); self.assertTrue(any('налог' in x['text'] for x in select(parts,'налог')))
    def test_word(self):
        from docx import Document
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a.docx';doc=Document();doc.add_paragraph('Договор');doc.save(p);self.assertEqual(extract(p)[0][1],'Договор')
    def test_excel(self):
        from openpyxl import Workbook
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a.xlsx';w=Workbook();w.active.append(['Цена',42]);w.save(p);w.close();self.assertIn('42',extract(p)[0][1])
    def test_unsupported(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a.exe';p.touch()
            with self.assertRaises(ValueError):extract(p)
