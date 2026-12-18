import tempfile, unittest, io, json
from pathlib import Path
from unittest.mock import patch
from nexus import piper_manager as m
class Response(io.BytesIO):
    def __init__(self,data):super().__init__(data); self.headers={'Content-Length':str(len(data))}
class PiperTests(unittest.TestCase):
    def test_install_verify_remove(self):
        with tempfile.TemporaryDirectory() as root:
            name=next(iter(m.VOICES))
            with patch.object(m.urllib.request,'urlopen',side_effect=[Response(b'model'),Response(b'{"audio":{"sample_rate":22050}}')]):p=m.install(root,name)
            self.assertTrue(m.verify(root,name))
            with self.assertRaises(ValueError):m.remove(root,name,str(p))
            p.write_bytes(b'changed'); self.assertFalse(m.verify(root,name)); m.remove(root,name); self.assertFalse(p.exists())
    def test_failed_download(self):
        with tempfile.TemporaryDirectory() as root:
            name=next(iter(m.VOICES))
            with patch.object(m.urllib.request,'urlopen',side_effect=[Response(b'model'),Response(b'bad')]):
                with self.assertRaises(ValueError):m.install(root,name)
            self.assertFalse(m.folder(root,name).exists())
    def test_invalid_name(self):
        with self.assertRaises(ValueError):m.folder('.', '../outside')
