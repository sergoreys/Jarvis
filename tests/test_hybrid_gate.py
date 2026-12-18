import tempfile,unittest
from unittest.mock import patch
from nexus.hybrid_evaluation import gate
from nexus.google_search import search
class HybridTests(unittest.TestCase):
    def test_unavailable_preserves(self):
        with tempfile.TemporaryDirectory() as d, patch('nexus.hybrid_evaluation.assess',side_effect=RuntimeError('offline')),patch('nexus.hybrid_evaluation.local_teacher.unload'):
            self.assertFalse(gate(d,[],[],{},None))
    def test_supported(self):
        rows=[{'question':'q','verdict':'correct'}]
        with tempfile.TemporaryDirectory() as d, patch('nexus.hybrid_evaluation.assess',return_value=rows),patch('nexus.hybrid_evaluation.fact',return_value=[{'verdict':'supported'},{'verdict':'supported'}]),patch('nexus.hybrid_evaluation.local_teacher.unload'):
            self.assertTrue(gate(d,rows,rows,{},None))
    def test_contradiction(self):
        rows=[{'question':'q','verdict':'correct'}]
        with tempfile.TemporaryDirectory() as d, patch('nexus.hybrid_evaluation.assess',return_value=rows),patch('nexus.hybrid_evaluation.fact',return_value=[{'verdict':'supported'},{'verdict':'contradicted'}]),patch('nexus.hybrid_evaluation.local_teacher.unload'):
            self.assertFalse(gate(d,rows,rows,{},None))
