import tempfile, unittest, json
from pathlib import Path
from nexus.curriculum import next_topic
from nexus.quality_engine import verified, admit
from nexus.learning_engine import HOSTS
class Advanced(unittest.TestCase):
    def test_curriculum(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(next_topic(d,['A','B']),'A: основные определения')
            self.assertEqual(next_topic(d,['A','B']),'B: основные определения')
            self.assertEqual(next_topic(d,['A','B']),'A: простые примеры')
    def test_quality(self):
        self.assertTrue(verified('Сколько будет 2 × 3?','6'))
        self.assertFalse(verified('2 + 3','6'))
        self.assertFalse(verified('Столица России?','Москва'))
        with tempfile.TemporaryDirectory() as d:
            home=Path(d); p=home/'teacher_review';p.mkdir(); f=p/'dialogue_1.json';f.write_text(json.dumps([{'question':'2 + 3','answer':'5'}]),encoding='utf-8')
            self.assertEqual(admit(home,home/'data'),1); self.assertFalse(f.exists());self.assertEqual(admit(home,home/'data'),0)
    def test_sources(self):
        self.assertIn('ru.wikisource.org',HOSTS);self.assertIn('ru.wikiversity.org',HOSTS)
