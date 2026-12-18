import unittest
from nexus.voice import Endpoint
class VoiceTest(unittest.TestCase):
    def test_long_speech(self):
        e=Endpoint(); self.assertFalse(e.update(0,False))
        for i in range(1,60): self.assertFalse(e.update(i,True))
        self.assertFalse(e.update(60,False)); self.assertTrue(e.update(61,False))
    def test_timeout(self):
        self.assertTrue(Endpoint().update(30,False))
    def test_pause(self):
        e=Endpoint(); e.update(1,True); self.assertFalse(e.update(2.9,False)); self.assertFalse(e.update(3,True)); self.assertTrue(e.update(5,False))
if __name__=='__main__': unittest.main()
