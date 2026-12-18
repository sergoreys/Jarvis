import tempfile, unittest, json
from pathlib import Path
from nexus.guardrails import budget_cleanup, history
class Guardrails(unittest.TestCase):
    def test_budget_protects_latest_previous_and_last_backup(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); (p/'backups').mkdir()
            for n in ('latest.pt','backups/previous.pt','backups/evaluation_1.pt','backups/evaluation_2.pt'):(p/n).write_bytes(b'x'*10)
            n,b,excess=budget_cleanup(p,1)
            self.assertEqual((n,b,excess),(1,10,29)); self.assertTrue((p/'latest.pt').exists()); self.assertTrue((p/'backups/previous.pt').exists())
    def test_no_latest(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); (p/'backups').mkdir(); (p/'backups/evaluation_1.pt').write_bytes(b'123'); self.assertEqual(budget_cleanup(p,1),(0,0,2))
    def test_history(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); (p/'evaluation.jsonl').write_text('broken\n'+json.dumps(dict(timestamp=1,before=dict(correct=1,total=2),after=dict(correct=2,total=2),accepted=True)))
            self.assertEqual(history(p),[(1.,1,2,2,2,True)])
