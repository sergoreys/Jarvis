import unittest, threading, sys
from unittest.mock import Mock, patch
from nexus import voice
class Voice860(unittest.TestCase):
    def test_cancel_before_speech(self):
        stop=threading.Event(); stop.set()
        engine=Mock()
        with patch.dict(sys.modules,{'pyttsx3':engine}): voice.speak('test',stop=stop)
        engine.init.assert_not_called()
    def test_interrupt_speech(self):
        stop=threading.Event(); engine=Mock(); engine.getProperty.return_value=[]; engine.isBusy.return_value=True; engine.iterate.side_effect=stop.set
        with patch.dict(sys.modules,{'pyttsx3':Mock(init=Mock(return_value=engine))}): voice.speak('test',stop=stop)
        engine.endLoop.assert_called_once(); engine.stop.assert_called()
    def test_cache(self):
        old=voice._cached_model; voice._cached_model=(None,None); vosk=Mock()
        try:
            with patch.dict(sys.modules,{'vosk':vosk}):
                self.assertIs(voice.recognition_model('a'),voice.recognition_model('a')); vosk.Model.assert_called_once_with('a'); voice.recognition_model('b'); self.assertEqual(vosk.Model.call_count,2)
        finally: voice._cached_model=old
