import tempfile, unittest
from pathlib import Path
from unittest.mock import patch, Mock
from nexus.task_validation import verify
from nexus.task_engine import execute, MARKER
from nexus.artifact_workspace import create

class ValidationTests(unittest.TestCase):
    def test_real_files(self):
        with tempfile.TemporaryDirectory() as root:
            for fmt in ('word','excel','pdf','powerpoint'):
                path=create(root,fmt,{'title':'Test','paragraphs':['Text'],'rows':[['A',1]],'slides':[{'title':'Test','bullets':['Text']}]})
                self.assertEqual(verify(root,fmt,'Файл создан: '+str(path)),path.resolve())
    def test_invalid(self):
        with tempfile.TemporaryDirectory() as root:
            p=Path(root)/'artifacts'/'bad.docx'; p.parent.mkdir(); p.write_text('bad')
            with self.assertRaises(Exception): verify(root,'word','Файл создан: '+str(p))
            with self.assertRaises(ValueError): verify(root,'word','Файл создан: '+str(Path(root)/'outside.docx'))
    def test_retry(self):
        with patch('nexus.artifact_workspace.command',side_effect=[ValueError(),'Файл создан: a.xlsx']) as cmd, patch('nexus.task_validation.verify'):
            out=execute('.',('цены','Excel',('excel',)),'m',Mock(),lambda q:'данные'+MARKER+'[1] https://example.org')
            self.assertEqual(cmd.call_count,2); self.assertIn('попыток: 2',out)
