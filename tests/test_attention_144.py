import unittest
try:
    import torch
except ImportError:
    torch=None

@unittest.skipIf(torch is None,'PyTorch unavailable')
class Attention144(unittest.TestCase):
    def test_outputs_and_gradients(self):
        from nexus.model import MultiHeadAttention
        m=MultiHeadAttention(4,4,16,12,0).eval()
        x=torch.randn(2,9,16,requires_grad=True)
        expected=m.proj(torch.cat([h(x) for h in m.heads],dim=-1))
        params=(x,*m.parameters())
        grads=torch.autograd.grad(expected.square().sum(),params)
        actual=m(x)
        torch.testing.assert_close(actual,expected)
        for a,b in zip(torch.autograd.grad(actual.square().sum(),params),grads):
            torch.testing.assert_close(a,b,atol=2e-5,rtol=2e-4)
    def test_checkpoint(self):
        from nexus.model import MultiHeadAttention
        m=MultiHeadAttention(2,4,8,8,0)
        self.assertIn('heads.0.query.weight',m.state_dict())
        m.load_state_dict(m.state_dict(),strict=True)
