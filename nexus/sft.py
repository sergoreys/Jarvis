"""Supervised dialogue fine-tuning with response-only loss and held-out questions."""
import hashlib, json, math, random, re, shutil, time
from pathlib import Path
from .cancellation import check, Cancelled
from .corpus import paths, read_text

PROMPT = 'Пользователь: '
ANSWER = '\nАссистент: '
END = '\nПользователь:'

def pairs(root, stop=None, selected_paths=None):
    seen=set(); result=[]
    for p in (paths(root) if selected_paths is None else selected_paths):
        check(stop)
        if p.stat().st_size > 10_000_000: continue
        try: text=read_text(p)
        except (OSError, UnicodeError): continue
        for m in re.finditer(r'(?ms)^Пользователь:[ \t]*(.*?)\nАссистент:[ \t]*(.*?)(?=\nПользователь:|\Z)',text):
            q,a=(s.strip() for s in m.groups())
            if not q or not a: continue
            key=(' '.join(q.casefold().split()),' '.join(a.split()))
            if key not in seen: seen.add(key); result.append((q,a))
    return result

def split_pairs(rows):
    groups={}
    for q,a in rows: groups.setdefault(' '.join(q.casefold().split()),[]).append((q,a))
    keys=sorted(groups,key=lambda k:hashlib.sha256(k.encode()).digest())
    if len(keys)<5: raise ValueError('SFT: добавьте минимум 5 разных вопросов с проверенными ответами.')
    n=max(1,len(keys)//5)
    return ([r for k in keys[n:] for r in groups[k]], [r for k in keys[:n] for r in groups[k]])

def example(tokenizer,q,a,block,stop=None):
    prefix=tokenizer.encode(PROMPT+q+ANSWER,stop)
    response=tokenizer.encode(a+END,stop)
    if not prefix or not response or len(prefix)+len(response)>block+1: return None
    ids=prefix+response
    x=ids[:-1]; y=[-100]*(len(prefix)-1)+response
    pad=block-len(x)
    return x+[0]*pad,y+[-100]*pad

def pack_examples(tokenizer, rows, block, stop=None, guard=lambda:None):
    """Compact CPU tensors; convert only sampled batches to int64."""
    import torch
    chunks=[]; pending=[]
    for q,a in rows:
        check(stop); guard()
        e=example(tokenizer,q,a,block,stop)
        if e is not None: pending.append(e)
        if len(pending)>=128:
            chunks.append(torch.tensor(pending,dtype=torch.int32)); pending.clear()
    if pending: chunks.append(torch.tensor(pending,dtype=torch.int32))
    check(stop); guard()
    result=torch.cat(chunks) if chunks else torch.empty((0,2,block),dtype=torch.int32)
    del chunks
    guard(); return result

def run(root,folder,config,stop=None,report=None,selected_paths=None):
    import torch
    from .model import create_model
    from .tokenizer import restore, ByteBPE
    from .resources import apply, check_ram, wait_for_memory, throttle
    from .adaptive import temperature_wait, record
    from .train import resume_config, save
    report=report or (lambda e:None)
    def phase(message):report(dict(kind='phase',message=message))
    root,folder=Path(root),Path(folder); folder.mkdir(parents=True,exist_ok=True)
    ck=folder/'latest.pt'; config=dict(config); config["model_arch"]="transformer_v2"; run_id='sft-'+str(time.time_ns())
    from .cycle_budget import budget
    stop=budget(stop,config)
    try:
        phase('SFT: проверка и подготовка диалогов…')
        check(stop); rows=pairs(root/'data',stop,selected_paths); tr,va=split_pairs(rows)
        state=torch.load(ck,map_location='cpu',weights_only=True) if ck.exists() else None
        if state is not None:
            config=resume_config(config,state); tok=restore(state['chars'])
        else: tok=ByteBPE.from_text('\n'.join(PROMPT+q+ANSWER+a+END for q,a in tr),size=config.get('vocab_target',384),stop=stop)
        phase('SFT: токенизация диалогов…')
        train=pack_examples(tok,tr,config['block_size'],stop,lambda:check_ram(config))
        val=pack_examples(tok,va,config['block_size'],stop,lambda:check_ram(config))
        if not len(train) or not len(val): raise ValueError('SFT: диалоги не помещаются в контекст; сократите вопросы/ответы.')
        print(f'SFT: обучение {len(train)}, проверка {len(val)}, пропущено длинных {len(rows)-len(train)-len(val)}')
        phase('SFT: загрузка модели…')
        device=apply(config); check_ram(config); torch.manual_seed(config.get('seed',1337)); rng=random.Random(config.get('seed',1337))
        model=create_model(tok.vocab_size,config).to(device); start=0
        if state is not None: model.load_state_dict(state['model']); start=int(state.get('iteration',0))
        del state
        lr=min(.0003,max(1e-6,float(config.get('learning_rate',.0003))))
        config['learning_rate']=lr
        opt=torch.optim.AdamW(model.parameters(),lr=lr)
        def batch(rows):
            rows=rows.to(device=device,dtype=torch.long); return rows[:,0,:],rows[:,1,:]
        def score():
            model.eval(); total=0.; count=0
            with torch.no_grad():
                for e in val:
                    check(stop); x,y=batch(e.unsqueeze(0)); loss=model(x,y)[1]; n=int((y!=-100).sum()); total+=float(loss)*n; count+=n
            model.train(); return total/count
        from .evaluation_engine import evaluate, permits, record as record_evaluation, CASES, EXTENDED_CASES
        phase('SFT: начальная оценка ответов…')
        answer_before=evaluate(model,tok,stop,EXTENDED_CASES if config.get('extended_quality_gate',False) else CASES,progress=lambda n,t:phase(f'SFT: начальная проверка ответов {n}/{t}')) if ck.exists() else None
        from .exam import begin as exam_begin, finish as exam_finish
        if ck.exists():phase('SFT: начальный независимый экзамен…')
        exam_session=exam_begin(model,tok,stop) if ck.exists() else None
        from .hybrid_evaluation import capture, gate
        hybrid_before=capture(model,tok,config,stop)
        phase('SFT: начальная проверочная ошибка…')
        baseline=score(); steps=max(1,int(config.get('max_iters',100))); bs=max(1,int(config.get('batch_size',2)))
        accum=max(1,min(32,int(config.get('gradient_accumulation',1))))
        report(dict(kind='plan',run=run_id,start=start,total=steps))
        for i in range(steps):
            check(stop); check_ram(config)
            if not wait_for_memory(config,stop): raise Cancelled()
            temperature_wait(config,device,stop); check(stop); t=time.monotonic(); opt.zero_grad(set_to_none=True); loss_sum=0.
            while True:
                try:
                    for _ in range(accum):
                        check(stop); x,y=batch(train[rng.choices(range(len(train)),k=bs)]); loss=model(x,y)[1]
                        if not torch.isfinite(loss): raise ValueError('SFT: неконечная ошибка; прежние веса сохранены')
                        (loss/accum).backward(); loss_sum+=float(loss.detach())/accum
                    break
                except torch.cuda.OutOfMemoryError:
                    opt.zero_grad(set_to_none=True)
                    if not config.get('adaptive_batch') or bs<=1: raise
                    from .adaptive_performance import reduced_batch
                    bs=reduced_batch(bs); loss_sum=0.
                    print('SFT: уменьшен Batch Size:',bs)
                torch.cuda.empty_cache()
            check(stop); torch.nn.utils.clip_grad_norm_(model.parameters(),1.); opt.step()
            report(dict(kind='step',iteration=start+i+1,done=i+1,total=steps,loss=loss_sum))
            record(root,iteration=start+i+1,run=run_id,batch=loss_sum)
            throttle(t,config,stop)
        phase('SFT: итоговая проверочная ошибка…')
        final=score(); report(dict(kind='eval',iteration=start+steps,train=loss_sum,val=final)); record(root,iteration=start+steps,run=run_id,train=loss_sum,val=final)
        print(f'SFT validation: {baseline:.4f} → {final:.4f}')
        if not math.isfinite(final) or final>baseline: return 'SFT: кандидат отклонён; прежние веса сохранены.'
        check(stop)
        if answer_before is not None:
            answer_after=evaluate(model,tok,stop,EXTENDED_CASES if config.get('extended_quality_gate',False) else CASES,progress=lambda n,t:phase(f'SFT: итоговая проверка ответов {n}/{t}')); accepted=permits(answer_before,answer_after)
            if not accepted: record_evaluation(folder,answer_before,answer_after,False)
            if not accepted: return 'SFT: ухудшение ответов; прежние веса сохранены.'
        if exam_session is not None:phase('SFT: итоговый независимый экзамен…')
        if exam_session is not None and not exam_finish(folder,model,tok,stop,exam_session):
            return 'SFT: независимая проверка не пройдена; прежние веса сохранены.'
        if hybrid_before is not None and not gate(folder,hybrid_before,capture(model,tok,config,stop),config,stop):
            save(folder/"sft_candidate.pt",model,opt,start+steps,tok,config,save_tokenizer=False,extra={"sft":True})
            return "SFT: гибридная проверка не пройдена; кандидат сохранён, прежние веса сохранены."
        phase('SFT: резервирование и сохранение весов…')
        if ck.exists():
            backup=folder/'backups'; backup.mkdir(exist_ok=True); shutil.copy2(ck,backup/('before_sft_'+str(time.time_ns())+'.pt'))
        check(stop); save(ck,model,opt,start+steps,tok,config,extra={'sft':True})
        if answer_before is not None: record_evaluation(folder,answer_before,answer_after,True)
        return f'SFT: сохранено {steps} шагов; проверочная ошибка {baseline:.4f} → {final:.4f}'
    except Cancelled: return 'SFT остановлено; прежние веса сохранены.'
