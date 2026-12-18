import unittest
from nexus.voice_metrics import VoiceTiming
class TimingTest(unittest.TestCase):
    def test_first_audio(self):
        times=iter([10,12,15]); t=VoiceTiming(lambda:next(times)); t.playback(); t.playback(); self.assertIn('2.00',t.report())
    def test_no_audio(self):
        times=iter([10,11]); t=VoiceTiming(lambda:next(times)); self.assertIn('нет',t.report())
