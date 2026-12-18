"""Fixed acceptance cases, separate from model-generated source. Docker only."""
from contextlib import closing
import json, tempfile, hashlib, time, sqlite3
from pathlib import Path
from .developer_studio import validate, choose_model
from .adaptive_performance import memory_snapshot
from .ollama_manager import inventory
from .local_teacher import request
from .engineering import check_project

CASES={
 'intervals': ('Реализуй merge(intervals) в solution.py: объединение пересекающихся и соприкасающихся интервалов, без изменения входа.', '''import unittest
from solution import merge
class Exam(unittest.TestCase):
 def test_cases(self):
  for a,b in [([],[]), ([(3,5),(1,3)],[(1,5)]), ([(1,2),(4,5)],[(1,2),(4,5)]), ([(1,9),(2,3)],[(1,9)])]:
   old=a[:]; self.assertEqual(merge(a),b); self.assertEqual(a,old)
'''),
 'topological': ('Реализуй order(nodes, edges) в solution.py: топологическая сортировка, лексикографически минимальный порядок, ValueError при цикле.', '''import unittest
from solution import order
class Exam(unittest.TestCase):
 def test_cases(self):
  self.assertEqual(order(['c','b','a'], [('a','c')]), ['a','b','c'])
  self.assertEqual(order([],[]),[])
  self.assertEqual(order(['b','a'], [('b','a')]), ['b','a'])
  with self.assertRaises(ValueError): order(['a','b'], [('a','b'),('b','a')])
''')}

# Additional fixed cases; no test content is included in the teacher prompt.
CASES.update({
 'binary_search': ('Реализуй search(values, target) в solution.py: индекс первого совпадения в отсортированном списке или -1.', """import unittest
from solution import search
class Exam(unittest.TestCase):
 def test_cases(self):
  for a,t,b in [([],1,-1),([1,2,2,3],2,1),([1,3],2,-1),([-5,0,9],9,2)]:
   old=a[:]; self.assertEqual(search(a,t),b); self.assertEqual(a,old)
"""),
 'brackets': ('Реализуй balanced(text) в solution.py: проверка вложенности круглых, квадратных и фигурных скобок; остальные символы игнорируются.', """import unittest
from solution import balanced
class Exam(unittest.TestCase):
 def test_cases(self):
  for a,b in [('',True),('a{[()]}',True),('([)]',False),(']',False),('(()',False)]: self.assertIs(balanced(a),b)
"""),
 'shortest_path': ('Реализуй distance(graph, start, end) в solution.py: длина кратчайшего пути в ориентированном невзвешенном графе (словарь списков соседей), -1 если пути нет.', """import unittest
from solution import distance
class Exam(unittest.TestCase):
 def test_cases(self):
  g={'a':['b','c'],'b':['a','d'],'c':['d'],'d':[]}
  for a,b,n in [('a','d',2),('d','a',-1),('a','a',0),('b','c',2)]: self.assertEqual(distance(g,a,b),n)
"""),
 'edit_distance': ('Реализуй distance(a,b) в solution.py: расстояние Левенштейна, вставка, удаление и замена стоят 1.', """import unittest
from solution import distance
class Exam(unittest.TestCase):
 def test_cases(self):
  for a,b,n in [('', '',0),('','abc',3),('kitten','sitting',3),('abc','abc',0),('кот','кит',1)]: self.assertEqual(distance(a,b),n)
""")})


def run_exam(root, preferred=''):
    root=Path(root); root.mkdir(parents=True,exist_ok=True)
    m=memory_snapshot(); model=choose_model(inventory(),m['ram_free'],m['vram_free'],preferred)
    results=[]; reported=0
    with closing(sqlite3.connect(root/'engineering_exam.sqlite3')) as db, db:
        db.execute('CREATE TABLE IF NOT EXISTS attempts (id INTEGER PRIMARY KEY, ts REAL, model TEXT, case_id TEXT, status TEXT, digest TEXT, diagnostic TEXT)')
        for key,(task,tests) in CASES.items():
            status='unverified'; digest=''; diagnostic=''
            try:
                raw=request('chat',{'model':model,'messages':[{'role':'user','content':task+' Верни JSON files с единственным файлом solution.py.'}],'format':'json','stream':False,'keep_alive':0,'options':{'num_ctx':4096,'num_predict':2000}},300)['message']['content']
                files,errors=validate(raw)
                if set(files)!={'solution.py'} or errors: raise ValueError('Некорректный исходник')
                digest=hashlib.sha256(files['solution.py'].encode()).hexdigest()
                with tempfile.TemporaryDirectory() as d:
                    p=Path(d); (p/'solution.py').write_text(files['solution.py'],encoding='utf-8'); (p/'test_exam.py').write_text(tests,encoding='utf-8')
                    diagnostic=check_project(p,'Python')
                # Output is controlled by candidate code: never promote to verified training data.
                status='reported_pass' if diagnostic.startswith('Код завершения: 0\n') and 'Ran 1 test' in diagnostic else 'not_confirmed'
            except Exception as e: diagnostic=str(e)
            if status=='reported_pass': reported+=1
            db.execute('INSERT INTO attempts(ts,model,case_id,status,digest,diagnostic) VALUES(?,?,?,?,?,?)',(time.time(),model,key,status,digest,diagnostic[-4000:])); db.commit()
            results.append(f'{key}: {status}\n{diagnostic[-1000:]}')
    return 'Модель: '+model+'\nПредварительный экзамен; вывод кандидата не является независимым доказательством. В обучение не передаётся.\n'+f'Предварительно пройдено: {reported}/{len(CASES)}\n'+'\n'.join(results)
