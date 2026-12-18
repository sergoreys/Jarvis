import unittest
from nexus.nextgen import calculate,compare
class Nextgen(unittest.TestCase):
 def test_calc(self): self.assertEqual(calculate('2*(3+4)'),14)
 def test_no_exec(self):
  with self.assertRaises(ValueError):calculate('__import__("os")')
 def test_compare(self):self.assertIn('Источников: 1',compare('касса',[('a','касса используется для регистрации расчетов.')]))
