import tempfile,unittest,json
from pathlib import Path
from unittest.mock import patch
from nexus.document_chat import answer_documents
from nexus.ocr_chat import image_text
class AdvancedDocumentTests(unittest.TestCase):
    def test_multiple(self):
        with tempfile.TemporaryDirectory() as d:
            paths=[Path(d)/n for n in ('a.txt','b.txt')]
            for i,p in enumerate(paths):p.write_text('Цена '+str(i),encoding='utf8')
            def req(e,p,t):
                evidence=json.loads(p['messages'][1]['content'])['evidence'];self.assertEqual(len(evidence),2);self.assertIn('b.txt',evidence[1]['location']);return {'message':{'content':'Сравнение'}}
            with patch('nexus.ollama_manager.inventory',return_value=[('test',1)]),patch('nexus.adaptive_performance.memory_snapshot',return_value={'ram_free':32*2**30,'vram_free':16*2**30}):
                self.assertIn('Сравнение',answer_documents(d,paths,'Цена',request=req))
    def test_limit(self):
        with self.assertRaises(ValueError):answer_documents('.', ['x']*5,'Цена')
    def test_ocr(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a.png';Image.new('RGB',(20,20)).save(p)
            with patch('pytesseract.image_to_string',return_value='Текст'):
                self.assertEqual(image_text(p),'Текст')
