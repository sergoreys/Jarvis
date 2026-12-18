import unittest
from nexus.profiles import profile, architecture
class Profiles(unittest.TestCase):
    def test_laptop(self):
        p=profile('balanced',7.7,8,False)
        self.assertEqual((p['ram_limit_gb'],p['cpu_threads'],p['batch_size']),(3,4,2))
        self.assertFalse(p['flash_attention'])
    def test_profiles(self):
        self.assertLess(profile('eco',16,8,False)['cpu_threads'],profile('max',16,8,False)['cpu_threads'])
    def test_architecture(self):
        a=architecture(8); self.assertEqual(a['n_embd']%a['n_head'],0)
