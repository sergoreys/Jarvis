import unittest
from nexus.smart_intelligence import distinct_hits, conflict_hints, source_rating, complex_query
class Smart(unittest.TestCase):
    def test_duplicates(self):
        self.assertEqual(len(distinct_hits([('a','Тест текста'),('b','тест  текста')],3)),1)
    def test_numbers(self):
        a='Стоимость обслуживания оборудования составляет 1000 рублей в месяц.'
        b=a.replace('1000','2000')
        self.assertEqual(len(distinct_hits([('a',a),('b',b)],3)),2)
        self.assertEqual(conflict_hints([('a',a),('b',b)]),[('a','b')])
    def test_source(self):
        self.assertGreater(source_rating('https://example.gov'),source_rating('http://example.com'))
        self.assertEqual(source_rating('https://example.gov.evil.com'),1)
    def test_complex(self):
        self.assertTrue(complex_query('Сравни модели'))
