import unittest
from nexus.autonomous_engine import choose_training
class AutonomousTests(unittest.TestCase):
    def test_alternation(self):
        self.assertEqual(choose_training(True,False,True),'corpus')
        self.assertEqual(choose_training(True,True,True),'sft')
    def test_disabled_or_new(self):
        self.assertEqual(choose_training(False,True,True),'corpus')
        self.assertEqual(choose_training(True,True,False),'corpus')
