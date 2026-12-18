import unittest
from unittest.mock import patch
from nexus.deep_research import Text, public_address
from nexus.research import research
class DeepTests(unittest.TestCase):
    def test_private(self):
        with patch('socket.getaddrinfo',return_value=[(0,0,0,'',('127.0.0.1',80))]):
            with self.assertRaises(ValueError): public_address('example.org',80)
    def test_html(self):
        p=Text(); p.feed('<p>Evidence</p><script>hidden</script>'); self.assertEqual(p.parts,['Evidence'])
    def test_integration(self):
        def req(e,p,t):
            self.assertIn('page_excerpt',p['messages'][-1]['content']); return {'message':{'content':'ok'}}
        out=research('Глубокое исследование: тема','a',req,lambda q,n:[['https://example.org','t','s']],fetch_page=lambda u:'page')
        self.assertIn('фрагменты страниц: 1',out)
