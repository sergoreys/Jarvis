import tempfile, unittest
from datetime import datetime, timezone, timedelta
from nexus.knowledge_store import save,command
from nexus.archive_retrieval import related_reports,archive_context
class RetrievalTests(unittest.TestCase):
    def test_rank_and_delete(self):
        with tempfile.TemporaryDirectory() as root:
            k=save(root,'Python документация','Описание Python')
            save(root,'Кассы','Торговля')
            self.assertEqual([k],[r['id'] for r in related_reports(root,'Python')])
            self.assertIn(k,command(root,'найди в архиве: Python',[]))
            self.assertIn('непроверенные',archive_context(root,'Python')['content'])
            command(root,'удали исследование:'+k,[])
            self.assertIsNone(archive_context(root,'Python'))
    def test_age(self):
        with tempfile.TemporaryDirectory() as root:
            save(root,'Python','Описание')
            self.assertFalse(related_reports(root,'Python')[0]['review_due'])
            self.assertTrue(related_reports(root,'Python',now=datetime.now(timezone.utc)+timedelta(days=31))[0]['review_due'])
    def test_missing(self):
        with tempfile.TemporaryDirectory() as root:
            self.assertEqual([],related_reports(root,'Python'))
