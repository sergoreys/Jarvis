import unittest
from nexus.exam import cases
class ExamTests(unittest.TestCase):
    def test_seed(self):
        self.assertEqual(cases(1),cases(1)); self.assertNotEqual(cases(1),cases(2))
    def test_answers(self):
        import re
        for i,(_,q,a) in enumerate(cases(42)):
            x,y=map(int,re.findall(r'\d+',q)); self.assertEqual(int(a),[x+y,x-y,min(x,y)][i%3])
