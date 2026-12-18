import unittest,json,tempfile
from unittest.mock import patch
from pathlib import Path
from nexus.developer_studio import validate,choose_model,develop
class DeveloperTests(unittest.TestCase):
    def raw(self,path,content):return json.dumps({'files':[{'path':path,'content':content}]})
    def test_paths(self):
        for p in ('../x.py','C:/x.py','a\\x.py','CON.py','x.exe','a//x.py'):
            with self.assertRaises(ValueError):validate(self.raw(p,'pass'))
    def test_syntax(self):
        self.assertTrue(validate(self.raw('main.py','def :'))[1]); self.assertFalse(validate(self.raw('main.py','print(1)'))[1])
    def test_model(self):
        g=2**30; self.assertEqual(choose_model([('general',4*g),('coder',2*g)],8*g,0),'coder')
        with self.assertRaises(ValueError):choose_model([('coder',20*g)],2*g,0)
    def test_project(self):
        g=2**30
        with tempfile.TemporaryDirectory() as d,patch('nexus.ollama_manager.inventory',return_value=[('coder',g)]),patch('nexus.developer_studio.memory_snapshot',return_value={'ram_free':8*g,'vram_free':0}),patch('nexus.developer_studio.request',side_effect=[{'message':{'content':self.raw('main.py','def :')}},{'message':{'content':self.raw('main.py','print(1)')}}]) as req:
            develop(d,'test'); self.assertEqual(req.call_count,2); self.assertEqual(next(Path(d).glob('*/main.py')).read_text(),'print(1)')
