import tempfile, unittest, threading
from pathlib import Path
from nexus.token_pipeline import tokenize, CHUNK
from nexus.tokenizer import ByteBPE
from nexus.cancellation import Cancelled
class PipelineTest(unittest.TestCase):
    def test_cache_and_boundaries(self):
        tok=ByteBPE.from_text('Привет мир '*100,270)
        parts=['Привет мир '*4000,'Другой текст']; events=[]
        with tempfile.TemporaryDirectory() as d:
            a=tokenize(tok,parts,d,report=events.append)
            self.assertEqual(tok.decode(a.tolist()),'\n\n'.join(parts))
            b=tokenize(tok,parts,d,report=events.append)
            self.assertTrue(a.equal(b)); self.assertEqual(events[-1]['hits'],3)
            tokenize(tok,[parts[0],'Новый текст'],d,report=events.append)
            self.assertEqual(events[-1]['hits'],2)
    def test_cancel_and_guard(self):
        with tempfile.TemporaryDirectory() as d:
            stop=threading.Event(); stop.set()
            with self.assertRaises(Cancelled): tokenize(ByteBPE(),['abc'],d,stop)
            def guard(): raise MemoryError('limit')
            with self.assertRaises(MemoryError): tokenize(ByteBPE(),['abc'],d,guard=guard)
            self.assertFalse(list(Path(d).glob('*.pt')))
