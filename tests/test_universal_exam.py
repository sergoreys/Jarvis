from contextlib import closing
import unittest, tempfile, sqlite3, json
from pathlib import Path
from unittest.mock import patch
from nexus import universal_exam as u
class UniversalExamTest(unittest.TestCase):
 def test_cases(self):
  self.assertEqual(len(u.cases(1)),12)
  self.assertNotEqual(u.cases(1)[0],u.cases(2)[0])
  self.assertEqual(u.normalize(' Низкий. '),'низкий')
 def test_scoring(self):
  with tempfile.TemporaryDirectory() as d, patch.object(u,'memory_snapshot',return_value={'ram_free':10,'vram_free':10}), patch.object(u,'inventory',return_value=[('model',1)]), patch.object(u,'fits_model',return_value=True), patch.object(u,'request',side_effect=[{'message':{'content':json.dumps({'answer':a})}} for _,_,a in u.cases(1)]):
   self.assertIn('12/12',u.run_exam(d,seed=1))
   with closing(sqlite3.connect(Path(d)/'universal_exam.sqlite3')) as db, db: self.assertEqual(db.execute("SELECT count(*) FROM attempts WHERE status='pass'").fetchone()[0],12)
