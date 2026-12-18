import unittest,tempfile,json
from pathlib import Path
from nexus.evolution_stats import session_stats
class StatsTest(unittest.TestCase):
    def test_only_completed_independent(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'evolution_history';p.mkdir()
            for i,state,practice in [(1,'complete',False),(2,'complete',True),(3,'running',False)]:
                (p/f'{i}.json').write_text(json.dumps(dict(state=state,practice=practice,rows=[dict(passed_model_review=True),dict(passed_model_review=False)])))
            (p/'4.json').write_text('bad')
            self.assertEqual(session_stats(d),[(1,2)])
    def test_empty(self):
        with tempfile.TemporaryDirectory() as d:self.assertEqual(session_stats(d),[])
