import unittest, queue
from types import SimpleNamespace
from nexus.shutdown import release_memory
class ShutdownTest(unittest.TestCase):
    def test_release(self):
        owner=SimpleNamespace(model=object(),tokenizer=object(),store=object(),messages=[1],q=queue.Queue(),auto_messages=queue.Queue())
        owner.q.put(1); owner.auto_messages.put(2)
        release_memory(owner)
        self.assertIsNone(owner.model); self.assertIsNone(owner.store)
        self.assertIsNone(owner.tokenizer); self.assertFalse(owner.messages)
        self.assertTrue(owner.q.empty()); self.assertTrue(owner.auto_messages.empty())
