import array, unittest
from nexus.acoustic import NoiseGate
class AcousticTests(unittest.TestCase):
    def test_quiet_attenuation(self):
        gate=NoiseGate(350); raw=array.array('h',[100]*1600).tobytes()
        for _ in range(20): out=gate.process(raw)
        self.assertLess(abs(array.array('h',out)[0]),30)
    def test_loud_onset_preserved(self):
        gate=NoiseGate(350)
        gate.process(array.array('h',[100]*1600).tobytes())
        raw=array.array('h',[2000,-2000]*800).tobytes()
        self.assertEqual(gate.process(raw),raw)
    def test_empty(self):
        self.assertEqual(NoiseGate().process(b''),b'')
