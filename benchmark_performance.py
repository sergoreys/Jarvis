"""Offline reproducible benchmark; no user data or checkpoints modified."""
import tempfile,time,json,random
from pathlib import Path
from nexus.tokenizer import ByteBPE
from nexus.token_pipeline import tokenize
import torch

def main():
    torch.set_num_threads(1)
    rng=random.Random(42)
    words='русский язык программирование математика пример учебный текст алгоритм данные компьютер модель обучение вопрос ответ система память скорость файл информация проверка'.split()
    text=' '.join(rng.choices(words,k=1200000))[:7897346]
    tok=ByteBPE.from_text(text[:32768],size=384)
    parts=[text[i:i+360000] for i in range(0,len(text),360000)]
    with tempfile.TemporaryDirectory() as d:
        start=time.perf_counter(); a=tokenize(tok,parts,Path(d)); cold=time.perf_counter()-start
        start=time.perf_counter(); b=tokenize(tok,parts,Path(d)); warm=time.perf_counter()-start
        assert torch.equal(a,b)
        print(json.dumps(dict(characters=len(text),files=len(parts),tokens=a.numel(),cold_seconds=cold,warm_seconds=warm,tensor_bytes=a.numel()*a.element_size()),indent=2))
if __name__=='__main__': main()
