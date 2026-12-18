import tempfile,unittest,threading
from pathlib import Path
from nexus.alice_scheduler import cycle
from nexus.cancellation import Cancelled
class AliceScheduler(unittest.TestCase):
    def test_rotation_and_delay(self):
        with tempfile.TemporaryDirectory() as d:
            calls=[]
            def fetch(root,topic,count,permitted,stop):calls.append(topic);return 'pending.json'
            cycle(d,['a','b'],True,fetch=fetch,now=1000)
            cycle(d,['a','b'],True,fetch=fetch,now=1179)
            cycle(d,['a','b'],True,fetch=fetch,now=1180)
            self.assertEqual(calls,['a','b'])
    def test_permission_and_stop(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):cycle(d,['a'],False)
            stop=threading.Event();stop.set()
            with self.assertRaises(Cancelled):cycle(d,['a'],True,stop)
    def test_queue_limit(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'alice_pending';p.mkdir()
            for i in range(10):(p/f'{i}.json').write_text('[]')
            self.assertIn('заполнена',cycle(d,['a'],True,fetch=lambda *a:self.fail('unexpected request')))
