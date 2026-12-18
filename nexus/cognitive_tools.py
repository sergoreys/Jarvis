"""Bounded local tools; model output never executes arbitrary code."""
from contextlib import closing
import ast, operator, math, re, json, sqlite3, hashlib
from pathlib import Path
OPS={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv,ast.Mod:operator.mod,ast.FloorDiv:operator.floordiv,ast.Pow:operator.pow}
def calculate(expression):
    if len(expression)>160: raise ValueError('Слишком длинное выражение')
    tree=ast.parse(expression,mode='eval')
    if sum(1 for _ in ast.walk(tree))>80: raise ValueError('Слишком сложное выражение')
    def visit(n):
        if isinstance(n,ast.Constant) and type(n.value) in (int,float): v=n.value
        elif isinstance(n,ast.UnaryOp) and type(n.op) in (ast.UAdd,ast.USub): v=visit(n.operand)*(1 if isinstance(n.op,ast.UAdd) else -1)
        elif isinstance(n,ast.BinOp) and type(n.op) in OPS:
            a,b=visit(n.left),visit(n.right)
            if isinstance(n.op,ast.Pow) and abs(b)>100: raise ValueError('Слишком большая степень')
            v=OPS[type(n.op)](a,b)
        else: raise ValueError('Недопустимое выражение')
        if type(v) not in (int,float) or abs(v)>10**100 or not math.isfinite(v): raise ValueError('Результат вне диапазона')
        return v
    return visit(tree.body)
def direct_expression(query):
    q=query.strip().replace('×','*').replace('÷','/').replace('−','-')
    q=re.sub(r'^(?:вычисли(?:те)?|посчитай(?:те)?|calculate)\s*:?\s*','',q,flags=re.I).rstrip('=? ').strip()
    return q if re.fullmatch(r'[0-9\s+*/%().-]+',q) and any(c.isdigit() for c in q) else None

def remember_calculation(root, expression, result):
    root=Path(root); root.mkdir(parents=True,exist_ok=True)
    with closing(sqlite3.connect(root/'verified_tools.sqlite3')) as db, db:
        db.execute('CREATE TABLE IF NOT EXISTS calculations (digest TEXT PRIMARY KEY, expression TEXT NOT NULL, result TEXT NOT NULL)')
        db.execute('INSERT OR REPLACE INTO calculations VALUES(?,?,?)',(hashlib.sha256(expression.encode()).hexdigest(),expression,str(result)))
        db.execute('DELETE FROM calculations WHERE rowid NOT IN (SELECT rowid FROM calculations ORDER BY rowid DESC LIMIT 2000)')

def tool_answer(root,query):
    expression=direct_expression(query)
    if expression is None:return None
    try: result=calculate(expression)
    except (ValueError,ArithmeticError,SyntaxError): return 'Не удалось вычислить выражение: проверьте синтаксис и допустимый диапазон.'
    try: remember_calculation(root,expression,result)
    except (OSError,sqlite3.Error): return f'{expression} = {result}\n\nЛокальный калькулятор; запись в память недоступна.'
    return f'{expression} = {result}\n\nПроверено локальным калькулятором, без генерации моделью.'
