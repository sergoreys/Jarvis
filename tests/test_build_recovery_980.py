import unittest
from pathlib import Path
from nexus.unified_audio import SessionInput
from unittest.mock import Mock
class RecoveryTests(unittest.TestCase):
 def test_close_clears_on_failure(self):
  source=SessionInput(); source.stream=Mock(); source.stream.stop.side_effect=RuntimeError('device disconnected'); source.audio.put(b'abc'); source.level=42
  with self.assertRaises(RuntimeError): source.close()
  self.assertIsNone(source.stream); self.assertTrue(source.audio.empty()); self.assertEqual(source.level,0)
 def test_build_recovery_contract(self):
  script=(Path(__file__).resolve().parents[1]/'build_progress.ps1').read_text(encoding='utf-8-sig')
  self.assertIn('Move-Item -LiteralPath $previousInstaller -Destination $output',script)
  self.assertIn('Get-FileHash -LiteralPath $output -Algorithm SHA256',script)
  self.assertLess(script.index('Output is not an MZ executable'),script.index("Progress 100 'BUILD SUCCESS'"))
