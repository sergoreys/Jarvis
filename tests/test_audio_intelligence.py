import array, threading, unittest
from nexus.audio_intelligence import SpeechGate, headset_turn
class AudioTests(unittest.TestCase):
    def test_sustained(self):
        g=SpeechGate(700,4); loud=array.array('h',[1000]*1600).tobytes(); quiet=array.array('h',[0]*1600).tobytes()
        self.assertFalse(g.feed(loud)); self.assertFalse(g.feed(quiet))
        for _ in range(3):self.assertFalse(g.feed(loud))
        self.assertTrue(g.feed(loud))
    def test_disabled(self):
        self.assertEqual(headset_turn(lambda:42,threading.Event(),threading.Event(),lambda _:None),42)
    def test_capture_preroll(self):
        from nexus.audio_intelligence import InterruptionCapture
        c=InterruptionCapture(SpeechGate(700,2),2)
        quiet=array.array('h',[0]*1600).tobytes(); loud=array.array('h',[1000]*1600).tobytes()
        self.assertFalse(c.feed(quiet)); self.assertFalse(c.feed(loud)); self.assertFalse(c.feed(loud)); self.assertTrue(c.feed(loud)); c.feed(quiet)
        self.assertEqual(c.pcm(),quiet+loud*3+quiet)
    def test_capture_bound(self):
        from nexus.audio_intelligence import InterruptionCapture
        c=InterruptionCapture(SpeechGate(100,2),1)
        loud=array.array('h',[1000]*1600).tobytes()
        for _ in range(500):c.feed(loud)
        self.assertEqual(len(c.pcm()),300*len(loud))
