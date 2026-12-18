import unittest
from pathlib import Path
class BuildAllTests(unittest.TestCase):
    def test_installer_entrypoint(self):
        root=Path(__file__).resolve().parents[1]
        self.assertIn('call BUILD_WINDOWS.bat',(root/'BUILD_ALL.bat').read_text())
        text=(root/'BUILD_WINDOWS.bat').read_text()
        self.assertIn('-NeuralVoice',text)
        self.assertNotIn('-ExeOnly',text)
        self.assertIn('JARVIS_AI_Studio_Setup.exe',text)
    def test_neural_build_pipeline(self):
        root=Path(__file__).resolve().parents[1]
        script=(root/'build_progress.ps1').read_text(encoding='utf-8-sig')
        self.assertLess(script.index('Installing neural voice dependencies'),script.index('building application'))
        self.assertIn('--neural-voice',script)
        self.assertIn('SynthesisConfig',script)
