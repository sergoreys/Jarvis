from contextlib import closing
import unittest,tempfile,json,sqlite3
from pathlib import Path
from unittest.mock import patch
from nexus.programming_exam import run_exam, CASES
class ExamTests(unittest.TestCase):
 def test_records_and_separate_tests(self):
  with tempfile.TemporaryDirectory() as d, patch('nexus.programming_exam.memory_snapshot',return_value={'ram_free':1,'vram_free':1}),patch('nexus.programming_exam.inventory',return_value=[]),patch('nexus.programming_exam.choose_model',return_value='coder'),patch('nexus.programming_exam.request',return_value={'message':{'content':json.dumps({'files':[{'path':'solution.py','content':'x=1'}]})}}) as req:
   def check(p,profile):
    self.assertTrue((p/'test_exam.py').exists()); return 'Код завершения: 0\nRan 1 test in 0s'
   with patch('nexus.programming_exam.check_project',side_effect=check): self.assertIn('reported_pass',run_exam(d))
   self.assertNotIn('assertEqual',str(req.call_args_list))
   with closing(sqlite3.connect(Path(d)/'engineering_exam.sqlite3')) as db, db: self.assertEqual(db.execute('select count(*) from attempts').fetchone()[0],len(CASES))

 def test_cases_compile(self):
  self.assertEqual(len(CASES),6)
  for task,tests in CASES.values():
   compile(tests,"test_exam.py","exec")
   self.assertNotIn("assertEqual",task)
