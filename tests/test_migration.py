from contextlib import closing
import unittest,tempfile,sqlite3
from pathlib import Path
from nexus.migration import migrate
class MigrationTest(unittest.TestCase):
    def test_copy_and_preserve(self):
        with tempfile.TemporaryDirectory() as d:
            old=Path(d)/'old'; new=Path(d)/'new'; old.mkdir(); new.mkdir()
            (old/'config.json').write_text('old'); (new/'config.json').write_text('new')
            (old/'checkpoints').mkdir(); (old/'checkpoints'/'latest.pt').write_bytes(b'weights')
            with closing(sqlite3.connect(old/'knowledge.sqlite3')) as c, c: c.execute('create table facts (x text)'); c.execute("insert into facts values ('test')")
            migrate(old,new); migrate(old,new)
            self.assertEqual((new/'config.json').read_text(),'new'); self.assertEqual((new/'checkpoints'/'latest.pt').read_bytes(),b'weights')
            with closing(sqlite3.connect(new/'knowledge.sqlite3')) as c, c: self.assertEqual(c.execute('select x from facts').fetchone(),('test',))
