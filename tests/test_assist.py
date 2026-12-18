import tempfile
from nexus.assist import summarize,correction
assert 'Источник: A' in summarize('касса', [('A','Касса используется для регистрации расчётов.')])
assert 'Недостаточно' in summarize('xyz', [('A','Касса используется для регистрации расчётов.')])
with tempfile.TemporaryDirectory() as d:
    p=correction(d,'Вопрос','Ответ'); assert 'Ответ' in p.read_text(encoding='utf-8')
print('PASS assist')
