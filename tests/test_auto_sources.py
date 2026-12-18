import unittest,tempfile,json
from pathlib import Path
from unittest.mock import patch,Mock
from nexus.auto_sources import cycle,dataset_cycle
from nexus.mastery import weak_topics
class Sources(unittest.TestCase):
 def test_rotation_and_dedup(self):
  with tempfile.TemporaryDirectory() as d:
   store=Mock()
   with patch('nexus.auto_sources.records',return_value=[('https://example.org/a','Title','Body')]):
    self.assertEqual(cycle(d,d,store,'topic'),1)
    self.assertEqual(cycle(d,d,store,'topic'),0)
   store.add.assert_called_once()
 def test_cursor(self):
  with tempfile.TemporaryDirectory() as d,patch('nexus.hf_datasets.download',return_value='следующее смещение: 100') as f:
   dataset_cycle(d,d,'a | b | c');dataset_cycle(d,d,'a | b | c');self.assertEqual(f.call_args.args[4],100)
 def test_weak(self):
  with tempfile.TemporaryDirectory() as d:
   Path(d,'evaluation.jsonl').write_text(json.dumps({'before':{'rows':[{'category':'math','passed':False},{'category':'language','passed':True}]},'after':None,'accepted':None}))
   self.assertEqual(weak_topics(d),['math'])
