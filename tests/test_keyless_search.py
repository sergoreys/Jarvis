import unittest, os, json, io
from unittest.mock import patch
from nexus import keyless_search as k
class KeylessTests(unittest.TestCase):
    def test_disabled(self):
        with patch.dict(os.environ,{'JARVIS_SEARXNG_URL':''}): self.assertEqual(k.searx('test'),[])
    def test_results(self):
        data={'results':[{'url':'https://example.org','title':'A','content':'B'},{'url':'file:///tmp/a'}]}
        with patch.dict(os.environ,{'JARVIS_SEARXNG_URL':'http://localhost:8080'}),patch.object(k,'urlopen',return_value=io.BytesIO(json.dumps(data).encode())) as call:
            self.assertEqual(k.searx('тест'),[['https://example.org','A','B']]); self.assertIn('format=json',call.call_args.args[0].full_url)
    def test_google_cooldown(self):
        with patch.object(k,'_next',float('inf')): self.assertEqual(k.google('test'),[])
