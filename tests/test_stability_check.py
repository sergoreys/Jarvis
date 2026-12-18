from stability_check import probe, benchmark

def test_probe_success():
    assert probe('x',lambda: 42)['detail']==42

def test_probe_failure():
    def fail(): raise ValueError('test')
    assert probe('x',fail)['status']=='fail'

def test_synthetic_benchmark():
    assert benchmark()['tokens_per_second']>0
