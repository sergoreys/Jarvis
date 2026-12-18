import tempfile, unittest, sqlite3
from pathlib import Path
from contextlib import closing
from nexus.confirmed_memory import command
from nexus.semantic_memory import hybrid
class PersistentTests(unittest.TestCase):
    def test_reuse_and_invalidate(self):
        with tempfile.TemporaryDirectory() as root:
            calls=[]
            def req(endpoint,payload,timeout):
                calls.append(len(payload['input']))
                return {'embeddings':[[1,0] for _ in payload['input']]}
            command(root,'Запомни факт: авто = Лада')
            hybrid(root,'машина','bge-m3',req,[])
            hybrid(root,'машина','bge-m3',req,[])
            command(root,'Запомни факт: авто = Волга')
            self.assertEqual(hybrid(root,'машина','bge-m3',req,[])[0]['value'],'Волга')
            self.assertEqual(calls,[2,1,2])
            command(root,'Забудь факт: авто')
            with closing(sqlite3.connect(Path(root)/'confirmed_facts.sqlite3')) as db:
                self.assertEqual(db.execute('SELECT count(*) FROM embeddings').fetchone()[0],0)
    def test_incremental(self):
        with tempfile.TemporaryDirectory() as root:
            for i in range(70):command(root,f'Запомни факт: ключ{i:03} = значение')
            calls=[]
            def req(e,p,t):
                calls.append(len(p['input']));return {'embeddings':[[1,0]]*len(p['input'])}
            for _ in range(3):hybrid(root,'запрос','bge-m3',req,[])
            self.assertEqual(calls,[65,7,1])
