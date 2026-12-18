import unittest,tempfile,threading,os
from unittest.mock import patch
from nexus import russian_search as r
class RussianSearchTests(unittest.TestCase):
    def test_fallback_dedup(self):
        r.COOLDOWN.clear()
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ,{'NEXUS_BRAVE_API_KEY':'test','NEXUS_SERPAPI_KEY':'test'}), patch.object(r,'brave',side_effect=RuntimeError('secret')), patch.object(r,'bing',return_value=[['https://ru.wikipedia.org/wiki/Test','Test','']]), patch.object(r,'duck',return_value=[['https://ru.wikipedia.org/wiki/Test','Test',''],['http://bad.test','bad','']]):
            logs=[]; rows=list(r.discover(d,'тема','запрос',threading.Event(),logs.append)); self.assertEqual(len(rows),1); self.assertNotIn('secret',str(logs)); self.assertIn('Brave',r.COOLDOWN)
        r.COOLDOWN.clear()
    def test_cancel(self):
        stop=threading.Event(); stop.set()
        from nexus.cancellation import Cancelled
        with self.assertRaises(Cancelled): list(r.discover('.', 'x','x',stop,print))
