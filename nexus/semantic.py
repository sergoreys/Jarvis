"""Local lexical similarity using character n-grams; no external model."""
import re, math
from collections import Counter

def vector(text):
    text=' '.join(re.findall(r'\w+',text.lower()))
    return Counter(text[i:i+3] for i in range(len(text)-2))

def similarity(a,b):
    a,b=vector(a),vector(b)
    den=math.sqrt(sum(x*x for x in a.values())*sum(x*x for x in b.values()))
    return sum(x*b[k] for k,x in a.items())/den if den else 0


def scorer(query):
    """Reuse query n-grams for each candidate instead of rebuilding them."""
    a=vector(query); norm=math.sqrt(sum(x*x for x in a.values()))
    def score(body):
        if not norm:return 0
        b=vector(body); den=norm*math.sqrt(sum(x*x for x in b.values()))
        return sum(x*b[k] for k,x in a.items())/den if den else 0
    return score
