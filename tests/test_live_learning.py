import json, tempfile, threading, time, unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from nexus.cancellation import Cancelled, network_call
from nexus.training_metrics import Metrics
from nexus.learning_engine import collect, COOLDOWN, call_api
from nexus.tokenizer import ByteBPE

class MemoryStore:
    def __init__(self):self.rows=[]
    def add(self,*row):self.rows.append(row)

class LiveLearningTests(unittest.TestCase):
    def setUp(self): COOLDOWN.clear()
    def test_stop_does_not_wait_for_socket(self):
        stop=threading.Event(); release=threading.Event(); entered=threading.Event()
        def slow():
            entered.set();release.wait(5);return 'late'
        def cancel():
            entered.wait(1);stop.set()
        t=threading.Thread(target=cancel);t.start()
        started=time.monotonic()
        try:
            with self.assertRaises(Cancelled):network_call(slow,stop,timeout=10)
            self.assertLess(time.monotonic()-started,.7)
        finally:release.set();t.join()

    def test_timeout_is_bounded(self):
        release=threading.Event()
        try:
            with self.assertRaises(TimeoutError):network_call(lambda:release.wait(5),timeout=.05)
        finally:release.set()
    def test_yandex_failure_falls_back_and_deduplicates(self):
        def api(host,stop,**kw):
            if kw.get('list')=='search':
                if host!='ru.wikibooks.org':raise TimeoutError('offline')
                return {'query':{'search':[{'title':'Учебник'}]}}
            return {'query':{'pages':{'1':{'pageid':1,'ns':0,'title':'Учебник','extract':'Открытый текст. '*100}}}}
        with tempfile.TemporaryDirectory() as d,patch('nexus.russian_search.discover',return_value=[]),patch('nexus.learning_engine.browser_search',side_effect=TimeoutError()),patch('nexus.learning_engine.yandex_configured',return_value=True),patch('nexus.learning_engine.search_yandex',side_effect=TimeoutError()),patch('nexus.learning_engine.call_api',side_effect=api):
            root=Path(d);store=MemoryStore();log=[];stop=threading.Event()
            self.assertEqual(collect('тема',root,store,stop,log.append),1)
            self.assertEqual(collect('тема',root,store,stop,log.append),0)
            self.assertEqual(len(store.rows),1)
            self.assertTrue(next((root/'self_learning').glob('*.txt')).name.startswith('Учебник'))
            self.assertTrue(any('прямой поиск' in line for line in log))

    def test_stop_before_download_does_not_save(self):
        stop=threading.Event();store=MemoryStore()
        def api(host,event,**kw):
            stop.set()
            return {'query':{'search':[{'title':'Test'}]}}
        with tempfile.TemporaryDirectory() as d,patch('nexus.russian_search.discover',return_value=[]),patch('nexus.learning_engine.browser_search',side_effect=TimeoutError()),patch('nexus.learning_engine.yandex_configured',return_value=False),patch('nexus.learning_engine.call_api',side_effect=api):
            self.assertEqual(collect('тема',Path(d),store,stop),0)
            self.assertEqual(store.rows,[])
            self.assertEqual(list(Path(d).rglob('*.txt')),[])
    def test_429_host_cooldown(self):
        stop=threading.Event()
        with patch.object(stop,'wait',return_value=False),patch('nexus.learning_engine.api',side_effect=HTTPError('https://example.com',429,'limit',{'Retry-After':'600'},None)):
            with self.assertRaises(HTTPError):call_api('ru.wikipedia.org',stop)
        self.assertGreater(COOLDOWN['ru.wikipedia.org']-time.monotonic(),590)

    def test_bpe_cancellable_without_changing_normal_encoding(self):
        tok=ByteBPE.from_text('Привет мир '*20)
        text='Русский язык и Python'
        self.assertEqual(tok.decode(tok.encode(text)),text)
        stop=threading.Event();stop.set()
        with self.assertRaises(Cancelled):tok.encode(text,stop)
        with self.assertRaises(Cancelled):ByteBPE.from_text(text,stop=stop)

    def test_graph_real_history_and_run_boundary(self):
        m=Metrics()
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'history.jsonl'
            p.write_text('\n'.join(json.dumps(x) for x in [
                dict(iteration=1,train=4,val=5),
                dict(run='x',iteration=5,train=3,val=4),
                dict(run='x',iteration=6,batch=2.8),
                dict(run='x',iteration=7,batch=2.7),
            ])+'\n{broken\n',encoding='utf-8')
            m.load(p)
            self.assertEqual(m.series(),([(6,2.8),(7,2.7)],[(5,4)]))
            m.add(dict(kind='step',iteration=8,loss=float('nan')))
            self.assertEqual(len(m.steps),2)
            m.add(dict(kind='plan',run='y'))
            self.assertEqual(m.series(),([],[]))
