import unittest,tempfile
from nexus.deep_research import Links
from nexus.research_journal import investigate,recent
class LinkTests(unittest.TestCase):
 def test_links(self):
  p=Links('https://example.org/a');p.feed('<a href="/b#x">B</a><a href="https://other.org/">X</a><a href="/b#y">B</a>');self.assertEqual(p.links,['https://example.org/b'])
 def test_crawl(self):
  with tempfile.TemporaryDirectory() as d:
   def fetch(u): return (u*100,['https://example.org/b'] if u.endswith('/a') else [])
   self.assertEqual(investigate(d,'topic',lambda q,n:[('https://example.org/a','','')],fetch),2)
   self.assertEqual(len(recent(d)),2)
