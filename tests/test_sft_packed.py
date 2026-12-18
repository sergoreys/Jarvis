import unittest, threading
import torch
from nexus.sft import pack_examples, example
from nexus.tokenizer import ByteBPE
from nexus.cancellation import Cancelled
class Packed(unittest.TestCase):
    def test_equivalence(self):
        t=ByteBPE(); rows=[('Вопрос '+str(i),'Ответ') for i in range(260)]
        result=pack_examples(t,rows,128)
        self.assertEqual(result.dtype,torch.int32)
        self.assertEqual(result.tolist(),[[x,y] for x,y in (example(t,q,a,128) for q,a in rows)])
    def test_cancel_and_guard(self):
        stop=threading.Event(); stop.set()
        with self.assertRaises(Cancelled): pack_examples(ByteBPE(),[('q','a')],128,stop)
        def guard(): raise MemoryError()
        with self.assertRaises(MemoryError): pack_examples(ByteBPE(),[('q','a')],128,guard=guard)
