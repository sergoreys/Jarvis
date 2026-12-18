import unittest,tempfile
from pathlib import Path
from nexus.corpus import read_text, paths, name, category, save_import
from nexus.train import resume_config
class CorpusTests(unittest.TestCase):
 def test_encoding(self):
  text='Толковый словарь русского языка. Программирование и обучение нейросети.'
  with tempfile.TemporaryDirectory() as d:
   for enc in ('cp1251','cp866','koi8-r','utf-16','utf-8-sig'):
    p=Path(d)/'a.txt'; p.write_bytes(text.encode(enc)); self.assertEqual(read_text(p),text)
 def test_paths(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d); p=save_import(root,'Тест: /', 'текст'); self.assertEqual(paths(root),[p]); self.assertEqual(category(p,root),'Мои файлы'); self.assertEqual(save_import(root,'Тест: /','текст'),p)
 def test_resume(self):
  self.assertEqual(resume_config({'block_size':128,'learning_rate':1.0},{'config':{'block_size':256}}),{'block_size':256,'learning_rate':.0003,'model_arch':'tinygpt_v1'})
