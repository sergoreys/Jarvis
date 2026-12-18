import unittest,sys
from unittest.mock import patch,MagicMock
from nexus.system_health import NvidiaMonitor,model_directory,install_ollama
class Health(unittest.TestCase):
    def test_nv_reuse(self):
        nv=MagicMock(); m=NvidiaMonitor()
        with patch.dict(sys.modules,{'pynvml':nv}):
            self.assertIsNotNone(m.sample()); self.assertIsNotNone(m.sample()); m.close()
        nv.nvmlInit.assert_called_once(); nv.nvmlShutdown.assert_called_once()
    def test_nv_failure_backoff(self):
        nv=MagicMock(); nv.nvmlInit.side_effect=RuntimeError(); m=NvidiaMonitor()
        with patch.dict(sys.modules,{'pynvml':nv}):
            self.assertIsNone(m.sample()); self.assertIsNone(m.sample())
        nv.nvmlInit.assert_called_once()
    def test_path(self):
        with patch.dict('os.environ',{'OLLAMA_MODELS':'/custom/models'}):self.assertEqual(model_directory().name,'models'); self.assertEqual(model_directory().parent.name,'custom')
    def test_install_missing(self):
        with patch('nexus.system_health.os.name','nt'),patch('nexus.system_health.shutil.which',return_value=None):
            with self.assertRaises(RuntimeError):install_ollama()
