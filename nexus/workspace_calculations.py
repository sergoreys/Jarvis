"""Evaluate bounded arithmetic, never spreadsheet formula code."""
from .cognitive_tools import calculate

def prepare_rows(rows, calculations):
    if not isinstance(calculations,list) or len(calculations)>100: raise ValueError('Некорректные расчёты')
    result=[list(r) for r in rows]; seen=set()
    for item in calculations:
        if not isinstance(item,dict): raise ValueError('Некорректный расчёт')
        r,c,e=item.get('row'),item.get('col'),item.get('expression')
        if type(r) is not int or type(c) is not int or not 0<=r<len(result) or not 0<=c<len(result[r]) or (r,c) in seen or not isinstance(e,str): raise ValueError('Некорректная ячейка расчёта')
        if result[r][c] is not None: raise ValueError('Расчёт требует пустую ячейку')
        try: value=calculate(e)
        except (ArithmeticError,SyntaxError,ValueError) as exc: raise ValueError('Недопустимый расчёт') from exc
        if abs(value)>10**15: raise ValueError('Число вне точности Excel')
        result[r][c]=value; seen.add((r,c))
    return result
