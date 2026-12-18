import unittest, torch
from nexus.model import MultiHeadAttention
from nexus.vector_index import VectorIndex
class PerformanceTests(unittest.TestCase):
    def test_attention_equivalence(self):
        m=MultiHeadAttention(2,4,8,8,0).eval(); x=torch.randn(2,5,8)
        expected=m.proj(torch.cat([h(x) for h in m.heads],dim=-1))
        torch.testing.assert_close(m(x),expected)
        m(x).sum().backward()
    def test_vector(self):
        rows=[('a','программирование python'),('b','кулинария суп')]
        self.assertEqual(VectorIndex().search(rows,'программирование',1)[0][0],'a')
