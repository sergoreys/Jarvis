import unittest, threading
from nexus.realtime_voice import phrases,speak_stream
class StreamingVoiceTests(unittest.TestCase):
    def test_phrases(self):
        self.assertEqual(phrases('Привет. Как дела'),(['Привет.'],' Как дела'))
    def test_overlap(self):
        heard=threading.Event(); spoken=[]
        def tokens():
            yield 'Привет. '
            self.assertTrue(heard.wait(2))
            yield 'Ответ.'
        def speak(text,stop):spoken.append(text);heard.set()
        self.assertEqual(speak_stream(tokens(),speak,threading.Event()),'Привет. Ответ.')
        self.assertEqual(spoken,['Привет.','Ответ.'])
    def test_cancel(self):
        stop=threading.Event();stop.set()
        self.assertEqual(speak_stream(['Нет'],lambda *a:self.fail(),stop),'')
