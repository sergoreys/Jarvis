import tempfile, unittest
from pathlib import Path
from nexus.intelligence_profiles import options, slot, initial, recommend
class ProfilesTest(unittest.TestCase):
    def test_hardware(self):
        self.assertEqual(recommend(7.5,8,False),2)
        self.assertEqual(recommend(32,16,True),5)
    def test_slots(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); old=root/'latest.pt'; old.write_bytes(b'old')
            self.assertEqual(initial(root,{},8,8,False),{'intelligence_level':0})
            for i in range(1,6):
                p=slot(root,i); p.mkdir(); (p/'latest.pt').write_bytes(bytes([i]))
            self.assertEqual(old.read_bytes(),b'old')
            self.assertEqual(len(set(slot(root,i) for i in range(6))),6)
    def test_architecture(self):
        for i in range(1,6):
            c=options(i); self.assertEqual(c['n_embd']%c['n_head'],0)
        with self.assertRaises(ValueError):options(6)
    def test_initial(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(initial(d,{},8,8,False)['intelligence_level'],2)
            self.assertEqual(initial(d,{'intelligence_level':1},8,8,False),{})
