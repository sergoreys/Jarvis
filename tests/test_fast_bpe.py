import random, unittest, threading
from nexus.tokenizer import ByteBPE
from nexus.cancellation import Cancelled
class FastBPE(unittest.TestCase):
    def test_exact(self):
        rng=random.Random(42)
        for alphabet in ['абвгде abc','aaaaabbb','0123456789']:
            text=''.join(rng.choices(alphabet,k=4000)); tok=ByteBPE.from_text(text,512)
            for sample in [text,text[::-1],text[:23], '', '🙂 русский']:
                expected=list(sample.encode())
                for i,pair in enumerate(tok.merges,256): expected=tok.merge(expected,pair,i)
                self.assertEqual(tok.encode(sample),expected)
    def test_cancel(self):
        stop=threading.Event();stop.set()
        with self.assertRaises(Cancelled): ByteBPE().encode('abc',stop)
