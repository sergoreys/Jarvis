import tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from nexus.hf_datasets import convert, download

class HFTests(unittest.TestCase):
    def test_formats(self):
        self.assertEqual(convert({'instruction':'Q','input':'X','output':'A'}),{'question':'Q\nX','answer':'A'})
        self.assertEqual(convert({'messages':[{'role':'user','content':'Q'},{'role':'assistant','content':'A'}]}),{'question':'Q','answer':'A'})
        self.assertIsNone(convert({'text':'article'}))
    def test_paging_import(self):
        def fake(base,endpoint,params,stop):
            start=params['offset']; n=min(params['length'],125-start)
            return {'rows':[{'row':{'question':f'Вопрос {i}','answer':f'Ответ {i}'}} for i in range(start,start+n)],'num_rows_total':125}
        with tempfile.TemporaryDirectory() as tmp, patch('nexus.hf_datasets.request',side_effect=fake):
            result=download(tmp,'a/b','default','train',0,125)
            self.assertIn('Добавлено: 125',result)
            self.assertIn('Добавлено: 0',download(tmp,'a/b','default','train',0,125))
            self.assertTrue((Path(tmp)/'hf_import_history.jsonl').exists())
