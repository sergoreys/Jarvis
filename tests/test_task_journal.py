import tempfile, unittest
from unittest.mock import patch, Mock
from nexus.task_engine import execute, MARKER
from nexus.task_journal import start, load, listing
class JournalTests(unittest.TestCase):
    def test_resume(self):
        with tempfile.TemporaryDirectory() as root:
            plan=('topic','task',('excel','pdf')); key=start(root,plan)
            with patch('nexus.task_validation.verify'), patch('nexus.artifact_workspace.command',side_effect=['Файл создан: a.xlsx',ValueError(),ValueError()]):
                execute(root,plan,'m',Mock(),lambda q:'report'+MARKER,job_id=key)
            self.assertEqual(load(root,key)[3],'partial')
            with patch('nexus.task_validation.verify'), patch('nexus.artifact_workspace.command',return_value='Файл создан: b.pdf') as gen:
                execute(root,plan,'m',Mock(),lambda q:self.fail('repeated research'),job_id=key)
                self.assertEqual(gen.call_count,1)
            self.assertEqual(load(root,key)[3],'done'); self.assertIn(key,listing(root,'журнал задач'))
