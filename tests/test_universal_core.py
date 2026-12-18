from contextlib import closing
import unittest, tempfile, sqlite3
from pathlib import Path
from nexus.universal_core import domain, profiles, select_model, study_report
class UniversalCoreTests(unittest.TestCase):
    def test_domain(self):
        self.assertEqual(domain('Переведи текст'),'language'); self.assertEqual(domain('2+3'),'math'); self.assertEqual(domain('Привет'),'general')
    def test_selection(self):
        models=[('a',100),('b',200),('huge',10**12)]
        self.assertEqual(select_model(models,2**30+1000,0,'a','math',{'b':{'math':(2,2)}}),'a')
        self.assertEqual(select_model(models,2**30+1000,0,'a','math',{'b':{'math':(3,3)}}),'b')
    def test_profiles(self):
        with tempfile.TemporaryDirectory() as d:
            with closing(sqlite3.connect(Path(d)/'universal_exam.sqlite3')) as db, db:
                db.execute('CREATE TABLE attempts(ts,model,domain,question,status)')
                db.executemany('INSERT INTO attempts VALUES(?,?,?,?,?)',[(1,'a','math','q','fail'),(2,'a','math','q','pass'),(3,'a','math','x','error')])
            self.assertEqual(profiles(d),{'a':{'math':(1,1)}}); self.assertIn('1/1',study_report(d))
