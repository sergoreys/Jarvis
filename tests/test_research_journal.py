import tempfile, unittest, threading
from nexus.research_journal import investigate,recent
from nexus.cancellation import Cancelled
class JournalTests(unittest.TestCase):
    def test_dedup(self):
        with tempfile.TemporaryDirectory() as d:
            search=lambda q,n:[('https://a.org/a','a',''),('https://b.org/b','b','')]
            fetch=lambda u:'Evidence '*100
            self.assertEqual(investigate(d,'topic',search,fetch),1)
            self.assertEqual(investigate(d,'topic',search,fetch),0)
            self.assertEqual(len(recent(d)),1)
    def test_cancel(self):
        with tempfile.TemporaryDirectory() as d:
            stop=threading.Event();stop.set()
            with self.assertRaises(Cancelled): investigate(d,'topic',None,None,stop)
