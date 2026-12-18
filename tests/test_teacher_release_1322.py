import ast
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, MagicMock, patch
from urllib.error import URLError, HTTPError
from nexus import local_teacher as teacher
from nexus.journal import classify
from nexus.task_queue import DownloadQueue

class DownloadDiagnosticsTests(unittest.TestCase):
    def test_refused_connection_reason_on_every_retry(self):
        opener=MagicMock()
        opener.open.side_effect=URLError(ConnectionRefusedError('connection refused'))
        messages=[]
        with patch.object(teacher,'build_opener',return_value=opener),patch.object(teacher.time,'sleep'):
            with self.assertRaisesRegex(RuntimeError,'127.0.0.1:11434'):
                teacher.pull('x',report=messages.append)
        self.assertEqual(opener.open.call_count,3)
        retries=[x for x in messages if 'Повтор' in x]
        self.assertEqual(len(retries),2)
        self.assertTrue(all(classify(x)=='warning' for x in retries))
    def test_http_failure_preserves_ollama_body(self):
        opener=MagicMock()
        opener.open.side_effect=HTTPError('http://127.0.0.1:11434/api/pull',404,'Not Found',{},io.BytesIO(b'{"error":"manifest not found"}'))
        with patch.object(teacher,'build_opener',return_value=opener):
            with self.assertRaisesRegex(RuntimeError,'HTTP 404: manifest not found'):
                teacher.pull('unknown')
        self.assertEqual(opener.open.call_count,1)
    def test_stream_error_retries(self):
        opener=MagicMock()
        bad=MagicMock();bad.__enter__.return_value=iter([b'{"error":"connection reset by peer"}'])
        good=MagicMock();good.__enter__.return_value=iter([b'{"status":"success"}'])
        opener.open.side_effect=[bad,good]
        with patch.object(teacher,'build_opener',return_value=opener),patch.object(teacher,'installed',return_value=['x:latest']),patch.object(teacher.time,'sleep'):
            self.assertIn('подтверждена',teacher.pull('x'))
        self.assertEqual(opener.open.call_count,2)
    def test_not_installed(self):
        with patch.object(teacher,'installed',return_value=['other:latest']):
            with self.assertRaisesRegex(RuntimeError,'не установлен'):teacher.require_installed('x')
    def test_confirmed_installed(self):
        with patch.object(teacher,'installed',return_value=['x:latest']):
            self.assertEqual(teacher.require_installed('x'),'x:latest')
    def test_journal_never_reports_retry_as_success(self):
        self.assertEqual(classify('Соединение прервано. Повтор 2/3; Ollama может использовать сохранённые слои.'),'warning')
        self.assertEqual(classify('Запуск цикла: поиск → подготовка материалов → обучение нейросети'),'info')
        self.assertEqual(classify('Модель скачана и подтверждена: x'),'success')

class QueueAndStartTests(unittest.TestCase):
    def test_persistent_failure_and_gate(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'q.json'; q=DownloadQueue(path=p)
            q.add('x'); self.assertTrue(q.blocks_learning()); q.start()
            q.retry_active('connection refused')
            q=DownloadQueue(path=p)
            self.assertTrue(q.blocks_learning());self.assertIn('connection refused',q.summary())
            self.assertIsNone(q.start());q.resume(); self.assertEqual(q.start(),'x:latest')
            q.finish();self.assertFalse(q.blocks_learning());self.assertNotIn('connection refused',q.summary())
    def test_clear_allows_new_download(self):
        q=DownloadQueue();q.add('x');q.start();q.retry_active('error');q.clear()
        self.assertFalse(q.blocks_learning());q.add('y')
        self.assertEqual(q.start(),'y:latest')
    def test_ui_rejects_start_while_queue_unfinished(self):
        # Exercise the actual early guard without loading Qt in headless environments.
        tree=ast.parse((Path(__file__).resolve().parents[1]/'nexus'/'qt_ui.py').read_text(encoding='utf-8'))
        window=next(x for x in tree.body if isinstance(x,ast.ClassDef) and x.name=='Window')
        method=next(x for x in window.body if isinstance(x,ast.FunctionDef) and x.name=='set_auto')
        ns={};exec(compile(ast.Module(body=[method],type_ignores=[]),'qt_ui.py','exec'),ns)
        ui=Mock();ui.auto={'enabled':False};ui.busy=set();ui.ev_schedule=None;ui.downloads=DownloadQueue();ui.downloads.add('x')
        ns['set_auto'](ui,True)
        self.assertIn('не запущено',ui.auto_status.setText.call_args.args[0]);ui.auto_log.appendPlainText.assert_called_once()
        self.assertFalse(ui.auto['enabled'])
