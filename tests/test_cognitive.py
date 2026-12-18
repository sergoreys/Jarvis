import unittest
from unittest.mock import patch
from nexus.cognitive import plan_task
class CognitiveTests(unittest.TestCase):
    def test_empty(self):
        with self.assertRaises(ValueError): plan_task(' ')
    def test_two_models(self):
        with patch('nexus.cognitive.inventory',return_value=[('coder',1),('other',1)]),patch('nexus.cognitive.memory_snapshot',return_value={'ram_free':10**10,'vram_free':0}),patch('nexus.cognitive.request',side_effect=[{'message':{'content':'plan'}},{'message':{'content':'review'}}]) as req:
            out=plan_task('task'); self.assertIn('Рецензент: other',out); self.assertIn('review',out); self.assertEqual(req.call_count,2)
    def test_single_model(self):
        with patch('nexus.cognitive.inventory',return_value=[('coder',1)]),patch('nexus.cognitive.memory_snapshot',return_value={'ram_free':10**10,'vram_free':0}),patch('nexus.cognitive.request',return_value={'message':{'content':'text'}}):
            self.assertIn('та же модель',plan_task('task'))
