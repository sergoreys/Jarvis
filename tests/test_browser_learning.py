import tempfile, threading, unittest, os
from pathlib import Path
from unittest.mock import patch
from nexus.learning_engine import collect
from nexus.open_materials import approved, Article

class Store:
    def __init__(self): self.rows=[]
    def add(self,*row): self.rows.append(row)

class BrowserLearning(unittest.TestCase):
    def test_browser_primary(self):
        rows=[('https://example.org/'+str(i),'Title','') for i in range(3)]
        with tempfile.TemporaryDirectory() as d, patch('nexus.learning_engine.browser_search',return_value=rows),patch('nexus.learning_engine.approved',return_value=True),patch('nexus.learning_engine.download',side_effect=[('Статья '+str(i),str(i)+' текст '*300) for i in range(3)]),patch('nexus.learning_engine.call_api') as wiki:
            store=Store(); self.assertEqual(collect('Русский язык',Path(d),store,threading.Event()),3); wiki.assert_not_called(); self.assertEqual(len(store.rows),3)
    def test_approval(self):
        with patch.dict(os.environ,{'NEXUS_APPROVED_HOSTS':'example.org'}):
            self.assertTrue(approved('https://example.org/a')); self.assertFalse(approved('https://example.org.evil.test/a')); self.assertFalse(approved('http://example.org/a'))
    def test_article(self):
        p=Article();p.feed('<title>Русский язык</title><main><nav>Меню</nav><p>Текст</p><script>bad</script></main>');self.assertEqual(p.parts,['Текст']);self.assertEqual(p.title,['Русский язык'])
