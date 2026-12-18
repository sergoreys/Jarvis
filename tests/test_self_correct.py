import unittest,tempfile,json
from pathlib import Path
from unittest.mock import patch
from nexus.self_correct import repair_project
class RepairTests(unittest.TestCase):
    def test_success_without_model(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); src=p/'src'; src.mkdir(); (src/'main.py').write_text('x=1')
            with patch('nexus.self_correct.check_project',return_value='Код завершения: 0\nRan 1 test in 0s'),patch('nexus.self_correct.request') as req:
                self.assertIn('прошла',repair_project(p/'out',src,'Python')); req.assert_not_called()
    def test_repair(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); src=p/'src'; src.mkdir(); (src/'main.py').write_text('x=1')
            raw=json.dumps({'files':[{'path':'main.py','content':'x=2'}]})
            with patch('nexus.self_correct.check_project',side_effect=['Код завершения: 1\nfail','Код завершения: 0\nRan 1 test in 0s']),patch('nexus.self_correct.memory_snapshot',return_value={'ram_free':10,'vram_free':10}),patch('nexus.self_correct.inventory',return_value=[]),patch('nexus.self_correct.choose_model',return_value='coder'),patch('nexus.self_correct.request',return_value={'message':{'content':raw}}):
                self.assertIn('Кандидат прошёл',repair_project(p/'out',src,'Python')); self.assertEqual((src/'main.py').read_text(),'x=1')
