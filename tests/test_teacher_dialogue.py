import tempfile, unittest, json
from pathlib import Path
from unittest.mock import patch
from nexus.teacher_dialogue import cycle
class DialogueTests(unittest.TestCase):
    def test_cycle(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); (p/'latest.pt').touch()
            replies=[{'message':{'content':'["Что такое число?"]'}},{'message':{'content':json.dumps([{'question':'Что такое число?','answer':'Математическое понятие.'}])}}]
            with patch('nexus.teacher_dialogue.lt.installed',return_value=['m']),patch('nexus.teacher_dialogue.lt.request',side_effect=replies),patch('nexus.teacher_dialogue.lt.unload') as u,patch('nexus.teacher_dialogue.student_answers',return_value=['Не знаю']),patch('psutil.virtual_memory') as vm:
                vm.return_value.available=4*2**30
                cycle(p,p,'m','математика',{})
                self.assertEqual(u.call_count,2)
                self.assertEqual(len(list((p/'teacher_review').glob('*.json'))),1)
                self.assertFalse((p/'data').exists())
    def test_no_checkpoint(self):
        with tempfile.TemporaryDirectory() as d:self.assertIn('сначала',cycle(d,d,'m','тема',{}))
    def test_multiple_rounds(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); (p/'latest.pt').touch()
            replies=[['Q'],[{'question':'Q','answer':'A'}],{'feedback':'first'},{'feedback':'second'}]
            with patch('nexus.teacher_dialogue.lt.installed',return_value=['m']),patch('nexus.teacher_dialogue.lt.request',side_effect=[{'message':{'content':json.dumps(r)}} for r in replies]),patch('nexus.teacher_dialogue.lt.unload'),patch('nexus.teacher_dialogue.student_answers',return_value=['answer']) as student,patch('psutil.virtual_memory') as vm:
                vm.return_value.available=4*2**30
                cycle(p,p,'m','topic',{'teacher_multiturn':True})
                self.assertEqual(student.call_count,3)
                self.assertIn('first',student.call_args.args[1][0])
                data=json.loads(next((p/'teacher_review').glob('*.source')).read_text())
                self.assertEqual(len(data['followup']),2)
