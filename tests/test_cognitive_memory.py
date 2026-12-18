import tempfile, unittest
from nexus.cognitive_memory import store,history
class CognitiveTests(unittest.TestCase):
 def test_conflict_and_dedup(self):
  with tempfile.TemporaryDirectory() as d:
   r=dict(question='Q',answer='A',verdict='supported',sources=[{'url':'https://a.org'},{'url':'https://b.org'}])
   self.assertFalse(store(d,r)['conflict']); store(d,r)
   self.assertEqual(len(history(d)),1)
   self.assertTrue(store(d,dict(r,answer='B'))['conflict'])
 def test_insufficient(self):
  with tempfile.TemporaryDirectory() as d:
   self.assertEqual(store(d,dict(question='Q',answer='A',verdict='supported',sources=[]))['verdict'],'insufficient')
