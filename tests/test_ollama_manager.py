import unittest
from unittest.mock import patch, MagicMock
from nexus import ollama_manager as m
class ManagerTest(unittest.TestCase):
    @patch.object(m,'request',return_value={'models':[{'name':'a:1','size':123}]})
    def test_inventory(self,r): self.assertEqual(m.inventory(),[('a:1',123)])
    @patch.object(m,'inventory',return_value=[('a:1',123)])
    @patch.object(m,'request',return_value={'models':[{'name':'a:1'}]})
    def test_loaded(self,r,i):
        with self.assertRaises(RuntimeError):m.remove_model('a:1')
    @patch.object(m,'inventory',side_effect=[[('a:1',123)],[]])
    @patch.object(m,'request',return_value={'models':[]})
    @patch.object(m,'build_opener')
    def test_delete(self,o,r,i):
        self.assertIn('удалена',m.remove_model('a:1'))
        self.assertEqual(o.return_value.open.call_args.args[0].get_method(),'DELETE')
