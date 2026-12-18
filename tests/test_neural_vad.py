import unittest
from unittest.mock import patch
from nexus.neural_vad import detector
class VadTests(unittest.TestCase):
    def test_disabled(self):
        with patch('nexus.neural_vad.NeuralGate') as gate:
            self.assertIsNone(detector(False,print));gate.assert_not_called()
    def test_fallback(self):
        messages=[]
        with patch('nexus.neural_vad.NeuralGate',side_effect=ImportError('missing')):
            self.assertIsNone(detector(True,messages.append))
        self.assertIn('порог громкости',messages[0])
