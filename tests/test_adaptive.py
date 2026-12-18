from contextlib import closing
import tempfile,unittest,json,sqlite3
from pathlib import Path
from nexus.adaptive import backup,record
class AdaptiveTests(unittest.TestCase):
    def test_backup(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); (p/'data').mkdir(); (p/'data'/'a.txt').write_text('test')
            with closing(sqlite3.connect(p/'knowledge.sqlite3')) as c, c:c.execute('create table x(a)');c.execute('insert into x values (1)')
            b=backup(p); self.assertEqual((b/'data'/'a.txt').read_text(),'test')
            with closing(sqlite3.connect(b/'knowledge.sqlite3')) as c, c:self.assertEqual(c.execute('select a from x').fetchone(),(1,))
    def test_record(self):
        with tempfile.TemporaryDirectory() as d:
            record(d,iteration=2,val=1.5);self.assertEqual(json.loads((Path(d)/'learning_history.jsonl').read_text())['val'],1.5)
