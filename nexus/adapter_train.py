"""Explicit offline PEFT experiment. Never replaces existing weights or adapters."""
import argparse
import json
import math
import os
import random
import shutil
import tempfile
from pathlib import Path
from .adapter_data import read_dataset

def encode_rows(tokenizer,rows,limit):
    result=[]
    eos=tokenizer.eos_token_id
    for q,a in rows:
        prefix=tokenizer.encode('Пользователь: '+q+'\nАссистент: ',add_special_tokens=True)
        answer=tokenizer.encode(a,add_special_tokens=False)
        if eos is not None: answer=answer+[eos]
        if len(prefix)<1 or len(answer)<1 or len(prefix)+len(answer)>limit:continue
        result.append((prefix+answer,[-100]*len(prefix)+answer))
    return result

def verdict(before,after):
    return math.isfinite(before) and math.isfinite(after) and after<before

def train_adapter(base,dataset,output,steps=40,context=256,rank=8,mode='cpu',confirmed=False):
    if not confirmed: raise ValueError('Нужно явно подтвердить запуск обучения')
    if not 1<=steps<=200 or not 64<=context<=1024 or rank not in (4,8,16) or mode not in ('cpu','cuda','qlora'):
        raise ValueError('Недопустимые параметры')
    base=Path(base).resolve(); output=Path(output).absolute()
    if not base.is_dir() or not (base/'config.json').is_file():raise ValueError('Выберите локальный каталог модели Transformers')
    weights=list(base.glob('*.safetensors'))
    if not weights:raise ValueError('Требуются локальные веса safetensors, не GGUF и не pickle')
    if output.exists() or output.is_symlink() or base==output.resolve() or base in output.resolve().parents:
        raise ValueError('Выберите новый выходной каталог вне базовой модели')
    tr,va,digest=read_dataset(dataset)
    os.environ['HF_HUB_OFFLINE']='1'; os.environ['TRANSFORMERS_OFFLINE']='1'; os.environ['HF_HUB_DISABLE_TELEMETRY']='1'
    import psutil
    import torch
    from transformers import AutoModelForCausalLM,AutoTokenizer
    from peft import LoraConfig,get_peft_model
    size=sum(p.stat().st_size for p in weights)
    if size<=0 or psutil.virtual_memory().available<max(2**30,size*(2 if mode=='cpu' else 1.2)+2**30):
        raise MemoryError('Недостаточно RAM для локальной модели и обучения')
    if mode!='cpu':
        if not torch.cuda.is_available():raise RuntimeError('Для выбранного режима требуется CUDA')
        free,_=torch.cuda.mem_get_info()
        if free<max(2**30,int(size*(0.6 if mode=='qlora' else 1.5))+2**30):
            raise MemoryError('Недостаточно свободной VRAM')
    torch.manual_seed(1337); torch.set_num_threads(max(1,min(4,os.cpu_count() or 1)))
    opts={'local_files_only':True,'trust_remote_code':False,'use_safetensors':True}
    tok=AutoTokenizer.from_pretrained(str(base),local_files_only=True,trust_remote_code=False)
    train=encode_rows(tok,tr,context); val=encode_rows(tok,va,context)
    if len(train)<4 or not val:raise ValueError('Слишком мало пар помещается в контекст')
    if mode=='qlora':
        from transformers import BitsAndBytesConfig
        from peft import prepare_model_for_kbit_training
        opts.update(quantization_config=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type='nf4',bnb_4bit_use_double_quant=True,bnb_4bit_compute_dtype=torch.float16),device_map={'':0})
        base_model=prepare_model_for_kbit_training(AutoModelForCausalLM.from_pretrained(str(base),**opts))
    else:
        opts['torch_dtype']=torch.float32 if mode=='cpu' else torch.float16
        base_model=AutoModelForCausalLM.from_pretrained(str(base),**opts).to('cpu' if mode=='cpu' else 'cuda')
    base_model.config.use_cache=False
    model=get_peft_model(base_model,LoraConfig(r=rank,lora_alpha=rank*2,lora_dropout=0.05,task_type='CAUSAL_LM',target_modules='all-linear'))
    device=model.get_input_embeddings().weight.device
    def loss(item):
        ids,labels=item
        return model(input_ids=torch.tensor([ids],device=device),labels=torch.tensor([labels],device=device)).loss
    def evaluate():
        model.eval()
        with torch.no_grad():
            weighted=[(float(loss(item).detach().cpu()),sum(x!=-100 for x in item[1])) for item in val]
        return sum(x*n for x,n in weighted)/sum(n for x,n in weighted)
    before=evaluate()
    if not math.isfinite(before):raise RuntimeError('Некорректная исходная проверочная ошибка')
    model.train()
    optimizer=torch.optim.AdamW([p for p in model.parameters() if p.requires_grad],lr=1e-4)
    rng=random.Random(1337)
    for step in range(steps):
        optimizer.zero_grad(set_to_none=True); value=loss(rng.choice(train))
        if not math.isfinite(float(value.detach().cpu())):raise RuntimeError('Ошибка обучения не конечна')
        value.backward(); torch.nn.utils.clip_grad_norm_([p for p in model.parameters() if p.requires_grad],1.0); optimizer.step()
        print(f'{step+1}/{steps}: loss={float(value.detach().cpu()):.4f}',flush=True)
    after=evaluate(); accepted=verdict(before,after)
    output.parent.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix='.adapter-',dir=output.parent))
    try:
        if accepted: model.save_pretrained(str(stage/'adapter'),safe_serialization=True)
        report={'status':'candidate' if accepted else 'rejected','mode':mode,'validation_loss_before':before,'validation_loss_after':after if math.isfinite(after) else None,'train_rows':len(train),'validation_rows':len(val),'steps':steps,'dataset_sha256':digest,'base_model':str(base),'rank':rank,'context':context,'note':'Улучшение loss не доказывает качество ответов. Адаптер не активирован.'}
        (stage/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        if output.exists():raise FileExistsError('Выходной каталог уже существует')
        stage.rename(output)
    finally:
        if stage.exists():shutil.rmtree(stage)
    return report

def main():
    parser=argparse.ArgumentParser(description='NEXUS — локальный эксперимент LoRA/QLoRA')
    parser.add_argument('--base',required=True); parser.add_argument('--dataset',required=True); parser.add_argument('--output',required=True)
    parser.add_argument('--steps',type=int,default=40); parser.add_argument('--context',type=int,default=256); parser.add_argument('--rank',type=int,default=8)
    parser.add_argument('--mode',choices=('cpu','cuda','qlora'),default='cpu'); parser.add_argument('--confirm',action='store_true')
    a=parser.parse_args()
    print(json.dumps(train_adapter(a.base,a.dataset,a.output,a.steps,a.context,a.rank,a.mode,a.confirm),ensure_ascii=False,indent=2))
if __name__=='__main__':main()
