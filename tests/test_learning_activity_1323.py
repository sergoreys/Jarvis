import ast
import datetime
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from nexus.learning_activity import Activity, load_last, persist

class ActivityTests(unittest.TestCase):
    def test_idle_heartbeat_and_real_steps(self):
        now=[10]
        a=Activity(lambda:now[0]);a.begin('Обучение')
        now[0]=45;self.assertIn('новых данных нет',a.live())
        a.event('Вычисление шагов',3,20)
        self.assertIn('3/20',a.live())
        self.assertNotIn('новых данных нет',a.live())
    def test_no_checkpoint_change_is_not_success(self):
        with tempfile.TemporaryDirectory() as d:
            ck=Path(d)/'latest.pt';ck.write_bytes(b'old')
            a=Activity();a.begin('Обучение',ck);a.event('Вычисление',4,4)
            r=a.finish(True,'Кандидат отклонён')
            self.assertFalse(r['checkpoint_updated']);self.assertIn('НЕ обновлена',r['summary']);self.assertEqual(r['steps'],4)
    def test_checkpoint_change_and_persistence(self):
        with tempfile.TemporaryDirectory() as d:
            ck=Path(d)/'latest.pt';a=Activity();a.begin('Обучение',ck)
            a.event('Вычисление',5,5);ck.write_bytes(b'weights')
            r=a.finish(True,'Веса сохранены')
            self.assertTrue(r['checkpoint_updated']);p=Path(d)/'result.json';persist(p,r)
            self.assertIn('5/5',load_last(p))
    def test_search_not_training(self):
        a=Activity();a.begin('Сбор знаний');self.assertIsNone(a.finish(True,3));self.assertIsNone(a.operation)

class SchedulerTests(unittest.TestCase):
    @staticmethod
    def method(name):
        tree=ast.parse((Path(__file__).resolve().parents[1]/'nexus'/'qt_ui.py').read_text(encoding='utf-8'))
        window=next(x for x in tree.body if isinstance(x,ast.ClassDef) and x.name=='Window')
        method=next(x for x in window.body if isinstance(x,ast.FunctionDef) and x.name==name)
        ns={'time':time,'datetime':datetime};exec(compile(ast.Module(body=[method],type_ignores=[]),'qt_ui.py','exec'),ns);return ns[name]
    def mock_window(self):
        ui=Mock();ui.closing=False;ui.storage_dialog_open=False;ui.busy=set();ui.ev_schedule=None;ui.downloads.blocks_learning.return_value=False
        ui.next_storage_cleanup=ui.next_backup_check=ui.next_hardware_poll=time.monotonic()+3600
        ui.next_auto=0;ui.auto={'enabled':True,'night':True,'minutes':5,'topics':'тема','learn':True,'web':False}
        ui.auto_ready_announced=True;ui.auto_eval_pending=False;ui.auto_force_corpus=False;ui.auto_pending=False;ui.teacher_turn=False;ui.alice_turn=False
        return ui
    def test_scheduler_between_hardware_polls(self):
        ui=self.mock_window()
        with patch('psutil.virtual_memory',return_value=Mock(percent=50)):
            self.method('scheduler_tick')(ui)
        ui.autonomous_train.assert_called_once()
    def test_memory_wait_has_reason(self):
        ui=self.mock_window()
        with patch('psutil.virtual_memory',return_value=Mock(percent=95)):
            self.method('scheduler_tick')(ui)
        ui.autonomous_train.assert_not_called();self.assertIn('ОЗУ',ui.auto_wait.call_args.args[0])
    def test_scheduler_error_pauses_and_reports(self):
        ui=self.mock_window();ui.scheduler_tick.side_effect=RuntimeError('test fault')
        self.method('tick')(ui)
        ui.set_auto.assert_called_once();self.assertFalse(ui.set_auto.call_args.args[0]);self.assertIn('test fault',ui.set_auto.call_args.kwargs['reason'])
        ui.update_auto_live.assert_called_once()
