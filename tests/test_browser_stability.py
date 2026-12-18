import unittest, threading
from unittest.mock import Mock, patch
from nexus import browser_engine as b
from nexus.cancellation import Cancelled
class Stability(unittest.TestCase):
    def test_challenge(self):
        page=Mock(url='https://yandex.ru/showcaptcha'); self.assertTrue(b.challenged(page))
        page.url='https://yandex.ru/search'; page.locator.return_value.count.return_value=0; self.assertFalse(b.challenged(page))
        page.locator.return_value.count.return_value=1; self.assertTrue(b.challenged(page))
    def test_cooldown(self):
        with patch.object(b,'_next',1000),patch.object(b.time,'monotonic',return_value=100):
            with self.assertRaisesRegex(RuntimeError,'Пауза'): b.search('test')
        self.assertTrue(b._lock.acquire(False)); b._lock.release()
    def test_cancel(self):
        stop=threading.Event(); stop.set()
        with self.assertRaises(Cancelled): b.search('test',stop=stop,manual=True)
