import unittest,tempfile,base64,io
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from nexus.vision_chat import prepare,capable,answer_image
class VisionTests(unittest.TestCase):
    def test_prepare(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a.png'; Image.new('RGB',(2000,1000)).save(p)
            with Image.open(io.BytesIO(base64.b64decode(prepare(p)))) as im:self.assertEqual(im.size,(1600,800))
    def test_capability(self):
        self.assertEqual(capable([('a',1),('b',2)],lambda e,p,t:{'capabilities':['vision'] if p['model']=='b' else ['completion']}),[('b',2)])
    def test_answer(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a.png';Image.new('RGB',(20,20)).save(p)
            def req(e,p,t):
                if e=='show':return {'capabilities':['vision']}
                self.assertTrue(p['messages'][1]['images'][0]);return {'message':{'content':'Описание'}}
            with patch('nexus.ollama_manager.inventory',return_value=[('vision',1)]),patch('nexus.adaptive_performance.memory_snapshot',return_value={'ram_free':32*2**30,'vram_free':16*2**30}):
                self.assertIn('Описание',answer_image(d,p,'Что здесь?',request=req))
