"""Independent model slots; shared corpus and knowledge database."""
from pathlib import Path
import os

PROFILES = [(128,2,4,256,1024),(256,4,4,256,2048),(384,6,6,512,4096),(512,8,8,1024,8192),(768,12,12,2048,16384)]
NAMES = ['Минимальный','Базовый','Средний','Продвинутый','Максимальный']
RAM = [4,8,12,16,32]

def recommend(ram, threads, cuda=False):
    return max(1,min(5 if cuda else 3, sum(ram>=x-.5 for x in RAM), 1 if threads<4 else 5))

def options(level):
    if type(level) is not int or not 1<=level<=5: raise ValueError('Уровень должен быть 1–5')
    e,l,h,b,v=PROFILES[level-1]
    return dict(intelligence_level=level,n_embd=e,n_layer=l,n_head=h,block_size=b,vocab_target=v,batch_size=1 if level>=3 else 2,gradient_accumulation=4,learning_rate=.0003,compile_model=False)

def slot(root,level):
    root=Path(root)
    if level==0:return root
    options(level)
    return root/f'level_{level}'

def hardware():
    import psutil, torch
    return psutil.virtual_memory().total/2**30, os.cpu_count() or 1, torch.cuda.is_available()

def initial(root,config,ram,threads,cuda):
    if 'intelligence_level' in config:return {}
    if (Path(root)/'latest.pt').exists():return {'intelligence_level':0}
    return options(recommend(ram,threads,cuda))
