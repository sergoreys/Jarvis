import unittest, array
from nexus.unified_audio import SessionInput, calibrated_threshold
class UnifiedAudioTests(unittest.TestCase):
 def test_bounded(self):
  s=SessionInput(); data=array.array('h',[500]*1600).tobytes()
  for _ in range(120):s.callback(data)
  self.assertEqual(s.audio.qsize(),100); self.assertEqual(s.dropped,20); self.assertEqual(s.level,500)
  s.clear(); self.assertTrue(s.audio.empty())
 def test_calibration(self):
  self.assertEqual(calibrated_threshold([100,100,100,3000]),380)
  self.assertEqual(calibrated_threshold([0]),100)
  with self.assertRaises(ValueError):calibrated_threshold([])
