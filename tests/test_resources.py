import unittest, threading, time
import torch
from nexus.resources import validate, apply, throttle
class Resources(unittest.TestCase):
    def test_ram_rounding(self):
        from unittest.mock import patch
        from types import SimpleNamespace
        from nexus.resources import ram_limit
        with patch('nexus.resources.psutil.virtual_memory',return_value=SimpleNamespace(total=int(7.7*2**30))):
            self.assertAlmostEqual(ram_limit({'ram_limit_gb':8}),7.7)
            self.assertEqual(ram_limit({'ram_limit_gb':4}),4)
            self.assertEqual(ram_limit({'ram_limit_gb':0}),0)
            for v in (-1,float('nan'),float('inf')):
                with self.assertRaises(ValueError): ram_limit({'ram_limit_gb':v})
    def test_cpu(self):
        self.assertEqual(apply({'device':'cpu','cpu_threads':1}).type,'cpu')
        self.assertEqual(torch.get_num_threads(),1)
    def test_invalid(self):
        for cfg in ({'cpu_threads':0},{'gpu_memory_percent':101},{'training_duty_percent':0},{'device':'bad'}):
            with self.assertRaises(ValueError): validate(cfg)
    def test_pause(self):
        start=time.monotonic(); throttle(start-.03,{'training_duty_percent':50}); self.assertGreaterEqual(time.monotonic()-start,.025)
    def test_stop(self):
        event=threading.Event(); event.set(); start=time.monotonic(); throttle(start-1,{'training_duty_percent':1},event); self.assertLess(time.monotonic()-start,.5)
if __name__=='__main__': unittest.main()
