import json, os, random, time, shutil, math
from pathlib import Path
import torch
import hashlib
from .cancellation import Cancelled, check
from contextlib import nullcontext
from .model import create_model
from .adaptive import record, temperature_wait
from .resources import apply, throttle, check_ram, wait_for_memory
from .tokenizer import CharTokenizer, ByteBPE, restore
from .corpus import paths as corpus_paths, read_text

ARCH_KEYS = ("block_size", "n_embd", "n_head", "n_layer", "dropout", "model_arch")
def resume_config(config, state):
    config = dict(config)
    for k in ARCH_KEYS:
        if k in state["config"]: config[k] = state["config"][k]
    config["model_arch"] = state["config"].get("model_arch", "tinygpt_v1")
    if config["learning_rate"] > .01: config["learning_rate"] = .0003
    return config

ROOT = Path(os.environ.get("NEXUS_HOME", Path(__file__).resolve().parents[1]))
DATA = ROOT / "data"
CKPT = ROOT / "checkpoints"
DEMO = """NEXUS — экспериментальная языковая модель.
Это демонстрационный текст для проверки обучения.
Модель учится предсказывать следующий символ в последовательности.
Собственная нейросеть создаётся с помощью архитектуры Transformer.
Обучение требует данных, времени и вычислительных ресурсов.
Привет! Как дела? Я изучаю русский язык.
Искусственный интеллект — это область компьютерных наук.
"""

def load_corpus(paths=None,stop=None,as_parts=False,guard=lambda:None):
    def bodies():
        nonlocal found
        for path in chosen:
            check(stop); guard()
            try:
                body=read_text(path)
                if body.strip():
                    found=True; yield body
            except (UnicodeError, OSError):
                print(f"Не удалось прочитать файл: {path.name}")
        if not found:
            if chosen: raise ValueError("Нет читаемого текста в выбранных материалах")
            yield DEMO * 30
    found=False
    chosen=list(paths if paths is not None else corpus_paths(DATA))
    from .dataset_clean import prepare_parts
    parts, stats = prepare_parts(bodies(), stop)
    print(f"Dataset Engine: файлов {stats.files}, дубликатов {stats.duplicates}, пустых {stats.empty}, символов {stats.original_chars} → {stats.clean_chars}")
    if not parts: raise ValueError("После очистки не осталось обучающего текста")
    return parts if as_parts else "\n\n".join(parts)

def main(stop_event=None, paths=None, quality_gate=False, backup=True, report=None):
    report=report or (lambda event: print(f"PROGRESS {event['done']}/{event['total']} loss={event['loss']:.4f}") if event["kind"]=="step" else None)
    try:
        return _train(stop_event,paths,quality_gate,backup,report)
    except MemoryError as exc:
        return f"Подготовка остановлена по лимиту памяти: {exc}; веса не изменены"
    except Cancelled:
        return 'Остановлено до начала итераций; веса не изменены'

def _train(stop_event, paths, quality_gate, backup, report):
    check(stop_event)
    run_id=str(time.time_ns())
    def phase(message): report({'kind':'phase','message':message})
    phase('Подготовка корпуса и словаря…')
    config = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    config["model_arch"] = "transformer_v2"
    from .cycle_budget import budget
    stop_event=budget(stop_event,config)
    existing = CKPT / "latest.pt"
    parent_stamp=None
    if existing.exists():
        stat=existing.stat(); parent_stamp=[stat.st_size,stat.st_mtime_ns]
    state = torch.load(existing, map_location="cpu", weights_only=True) if existing.exists() else None
    if state is not None:
        config = resume_config(config, state)
        print("Архитектура восстановлена из checkpoint; словарь сохранён.")
    random.seed(config["seed"])
    torch.manual_seed(config["seed"])
    device = apply(config)
    check_ram(config)
    from .token_pipeline import tokenize, corpus_key
    def guard():
        check(stop_event); check_ram(config)
        if not wait_for_memory(config,stop_event): raise Cancelled()
    parts = load_corpus(paths,stop_event,as_parts=True,guard=guard)
    guard()
    sample = ""
    for part in parts:
        sample += ("\n\n" if sample else "") + part[:100000-len(sample)]
        if len(sample)>=100000: break
    sample=sample[:100000]
    tokenizer = restore(state["chars"]) if state is not None else ByteBPE.from_text(sample,size=config.get("vocab_target",384),stop=stop_event)
    CKPT.mkdir(parents=True,exist_ok=True)
    key = corpus_key(tokenizer,parts)
    phase("Преобразование материалов в токены…")
    ids = tokenize(tokenizer,parts,CKPT/'token_cache_v1',stop_event,guard,report)
    del parts, sample
    if len(ids) < config["block_size"] + 2:
        raise ValueError("Слишком мало текста. Добавьте больше текста в папку data.")
    check_ram(config)
    split = int(0.9 * len(ids))
    train_data, val_data = ids[:split], ids[split:]
    if len(train_data) <= config["block_size"]:
        raise ValueError("Недостаточно текста для выбранного контекста")
    if len(val_data) <= config["block_size"]:
        # Reserve a separate validation segment, never reuse training tokens.
        reserve = config["block_size"] + 2
        if len(ids) < 2 * reserve:
            raise ValueError("Недостаточно текста для независимой проверки. Добавьте материалы или уменьшите контекст.")
        train_data, val_data = ids[:-reserve], ids[-reserve:]

    if config.get('native_replay',False) and quality_gate:
        from .replay_learning import examples
        replay=examples(ROOT)
        if replay:
            extra=tokenizer.encode('\n'.join(replay))[:min(8192,len(train_data)//10)]
            if extra: train_data=torch.cat((train_data,torch.tensor(extra,dtype=train_data.dtype)))
            key=hashlib.sha256((key+repr(extra)).encode()).hexdigest()
            phase(f'Повторение подтверждённых знаний: {len(replay)} примеров')
    offsets = torch.arange(config["block_size"])
    def get_batch(source):
        max_start = len(source) - config["block_size"] - 1
        starts = torch.randint(max_start + 1, (config["batch_size"],))
        indices = starts[:, None] + offsets[None, :]
        x, y = source[indices], source[indices + 1]
        return x.to(device,dtype=torch.long), y.to(device,dtype=torch.long)

    check(stop_event)
    phase("Загрузка модели и оптимизатора…")
    model = create_model(tokenizer.vocab_size, config).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=config["learning_rate"], fused=device.type == "cuda")
    amp = device.type == "cuda" and config.get("mixed_precision", True)
    dtype = torch.bfloat16 if amp and torch.cuda.is_bf16_supported() else torch.float16
    scaler = torch.amp.GradScaler("cuda", enabled=amp and dtype == torch.float16)
    accumulation = max(1, min(32, int(config.get("gradient_accumulation", 1))))
    checkpoint_path = CKPT / "latest.pt"
    start_iter = 0
    if checkpoint_path.exists():
        try:
            if state.get("chars") == tokenizer.chars and all(state.get("config", {}).get(k) == config[k] for k in ("block_size", "n_embd", "n_head", "n_layer")):
                model.load_state_dict(state["model"])
                
                if state.get("optimizer") is not None: optimizer.load_state_dict(state["optimizer"])
                if state["config"].get("learning_rate",0) > .01:
                    optimizer.state.clear()
                    print("Сброшены моменты оптимизатора после чрезмерной скорости обучения; веса сохранены.")
                for group in optimizer.param_groups: group["lr"] = config["learning_rate"]
                start_iter = int(state.get("iteration", 0))
                print(f"Продолжаем с итерации {start_iter}.")
            else:
                raise ValueError("Словарь или архитектура изменились. Переместите latest.pt для нового обучения.")
        except Exception as exc:
            raise RuntimeError(f"Checkpoint не загружен: {exc}") from exc

    del state
    check(stop_event)
    if config.get('adaptive_batch') and device.type == 'cuda':
        while True:
            check(stop_event)
            try:
                xb,yb=get_batch(train_data)
                model(xb,yb)[1].backward()
                optimizer.zero_grad(set_to_none=True)
                break
            except torch.cuda.OutOfMemoryError:
                optimizer.zero_grad(set_to_none=True)
                if config['batch_size']<=1: raise
                config['batch_size']=max(1,config['batch_size']//2)
            torch.cuda.empty_cache()
        print('Подобран Batch Size:',config['batch_size'])
    from .performance import configure
    forward = configure(model,config)
    def estimate():
        model.eval()
        result = {}
        with torch.no_grad():
            for name, source in (("train", train_data), ("val", val_data)):
                losses = []
                for _ in range(config["eval_iters"]):
                    check(stop_event)
                    xb, yb = get_batch(source)
                    _, loss = forward(xb, yb)
                    losses.append(loss.item())
                result[name] = sum(losses) / len(losses)
        model.train()
        return result

    print(f"Токенов в словаре: {tokenizer.vocab_size}; параметров: {sum(p.numel() for p in model.parameters()):,}")
    print(f"Устройство: {device}. Число дополнительных итераций: {config['max_iters']}")
    def fixed_validation():
        model.eval()
        with torch.no_grad():
            n=min(8,len(val_data)-config['block_size'])
            starts=[i*(len(val_data)-config['block_size']-1)//max(1,n-1) for i in range(n)]
            losses=[]
            for i in starts:
                check(stop_event)
                x=val_data[i:i+config['block_size']].unsqueeze(0).to(device,dtype=torch.long)
                y=val_data[i+1:i+config['block_size']+1].unsqueeze(0).to(device,dtype=torch.long)
                losses.append(forward(x,y)[1].item())
        model.train()
        return sum(losses)/len(losses)
    phase("Начальная оценка качества…" if quality_gate else "Начало обучения…")
    baseline=fixed_validation() if quality_gate else None
    from .evaluation_engine import evaluate, permits, record as record_evaluation, CASES, EXTENDED_CASES, backup_checkpoint
    answer_before=evaluate(model,tokenizer,stop_event,EXTENDED_CASES if config.get('extended_quality_gate',False) else CASES,progress=lambda n,t:phase(f'Начальная проверка ответов: {n}/{t}')) if quality_gate and existing.exists() else None
    from .exam import begin as exam_begin, finish as exam_finish
    if quality_gate and existing.exists():phase('Начальный независимый экзамен…')
    exam_session=exam_begin(model,tokenizer,stop_event) if quality_gate and existing.exists() else None
    from .hybrid_evaluation import capture, gate
    if quality_gate and config.get('hybrid_gate'):phase('Начальная гибридная проверка…')
    hybrid_before=capture(model,tokenizer,config,stop_event) if quality_gate else None
    check(stop_event)
    candidate_path=CKPT/"interrupted.pt"
    if quality_gate and candidate_path.exists():
        candidate=None
        try:
            candidate=torch.load(candidate_path,map_location="cpu",weights_only=True)
            compatible=(candidate.get("parent_stamp")==parent_stamp and candidate.get("corpus_key")==key
                and candidate.get("chars")==tokenizer.chars
                and all(candidate.get("config",{}).get(k,"tinygpt_v1" if k=="model_arch" else None)==config[k] for k in ARCH_KEYS)
                and int(candidate.get("iteration",0))>start_iter)
            if compatible:
                # Model shapes must match before any state is applied.
                current=model.state_dict()
                incoming=candidate["model"]
                compatible=current.keys()==incoming.keys() and all(current[k].shape==incoming[k].shape for k in current)
            if compatible:
                model.load_state_dict(candidate["model"])
                
                if candidate.get("optimizer") is not None: optimizer.load_state_dict(candidate["optimizer"])
                for group in optimizer.param_groups:group["lr"]=config["learning_rate"]
                start_iter=int(candidate["iteration"])
                print(f"Продолжаем незавершённый кандидат с итерации {start_iter}; сравнение с проверенной моделью сохранено.")
            else:print("Незавершённый кандидат оставлен в архиве: изменился корпус или исходные веса.")
        except Exception as exc:
            # Loading optimizer could fail after model weights were loaded. Do not continue with a mixed state.
            raise RuntimeError(f"Не удалось безопасно восстановить незавершённый кандидат: {exc}. Переименуйте interrupted.pt, чтобы продолжить с latest.pt.") from exc
        finally:
            del candidate
    check(stop_event)
    if config.get('native_lora',False) and quality_gate and existing.exists() and config['model_arch']=='transformer_v2':
        from .native_optimization import attach_lora
        attach_lora(model,max(1,min(64,int(config.get('native_lora_rank',4)))))
        optimizer=torch.optim.AdamW((p for p in model.parameters() if p.requires_grad),lr=config['learning_rate'])
        forward=model
        phase('LoRA: обучение адаптеров с контролем качества')
    report({"kind":"plan","run":run_id,"start":start_iter,"total":config["max_iters"]})
    if checkpoint_path.exists() and backup:
        phase('Резервная копия исходных весов…')
        backup=CKPT/'backups';backup.mkdir(exist_ok=True)
        shutil.copy2(checkpoint_path,backup/'previous.pt')
    def commit(iteration):
        if quality_gate:
            phase("Итоговая проверка качества…")
            score=fixed_validation()
            print(f'Контроль loss: {baseline:.4f} -> {score:.4f}')
            if not math.isfinite(score) or score>baseline:
                print('Кандидат отклонён; прежние веса сохранены.');return False
        if answer_before is not None:
            answer_after=evaluate(model,tokenizer,stop_event,EXTENDED_CASES if config.get('extended_quality_gate',False) else CASES,progress=lambda n,t:phase(f'Итоговая проверка ответов: {n}/{t}'))
            accepted=permits(answer_before,answer_after)
            if not accepted: record_evaluation(CKPT,answer_before,answer_after,False)
            print(f"Оценка ответов: {answer_before['correct']} → {answer_after['correct']} / {answer_after['total']}")
            if not accepted: return False
            if backup: backup_checkpoint(CKPT)
        if exam_session is not None:phase('Итоговый независимый экзамен…')
        if exam_session is not None and not exam_finish(CKPT,model,tokenizer,stop_event,exam_session):
            return False
        if hybrid_before is not None:
            phase("Смысловая и интернет-проверка…")
            if not gate(CKPT,hybrid_before,capture(model,tokenizer,config,stop_event),config,stop_event): return False
        check(stop_event)
        phase("Сохранение контрольной точки…")
        save(checkpoint_path, model, optimizer, iteration, tokenizer, config)
        if answer_before is not None: record_evaluation(CKPT,answer_before,answer_after,True)
        return True
    model.train()
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=max(1,config["max_iters"]), eta_min=config["learning_rate"]*0.1) if config.get("adaptive_lr") else None
    interval=max(1,int(config.get("recovery_interval",50)))
    best=float("inf"); stale=0
    completed = start_iter
    def stopped():
        if completed==start_iter:
            return "Остановлено: ни одного нового шага, веса не изменены"
        phase("Остановка: сохранение завершённых шагов…")
        # Never publish an unvalidated candidate as the accepted model.
        target=CKPT/"interrupted.pt" if quality_gate else checkpoint_path
        save(target,model,optimizer,completed,tokenizer,config,save_tokenizer=not quality_gate,extra={"parent_stamp":parent_stamp,"corpus_key":key} if quality_gate else None)
        return (f"Остановлено: {completed-start_iter} шагов. Кандидат сохранён в interrupted.pt; прежние проверенные веса не изменены."
                if quality_gate else f"Остановлено: {completed-start_iter} шагов, веса сохранены.")
    try:
        for iteration in range(start_iter, start_iter + config["max_iters"]):
            check(stop_event)
            check_ram(config)
            if not wait_for_memory(config,stop_event): raise Cancelled()
            if config.get("adaptive_resources",True) and iteration % 20 == 0:
                from .performance import budget
                torch.set_num_threads(budget(config))
            temperature_wait(config,device,stop_event)
            check(stop_event)
            started = time.monotonic()
            if iteration % config["eval_interval"] == 0:
                phase("Промежуточная оценка качества…")
                losses = estimate()
                check(stop_event)
                print(f"Итерация {iteration}: train loss {losses['train']:.4f}, val loss {losses['val']:.4f}")
                record(ROOT,iteration=iteration,run=run_id,**losses)
                report(dict(kind="eval",iteration=iteration,**losses))
                if losses['val'] < best-0.001: best=losses['val']; stale=0
                else: stale+=1
                if config.get('early_stopping') and stale>=int(config.get('patience',3)):
                    print('Early stopping'); break
            optimizer.zero_grad(set_to_none=True)
            batch_sum=None
            for micro in range(accumulation):
                check(stop_event)
                xb, yb = get_batch(train_data)
                with torch.autocast(device_type="cuda", dtype=dtype) if amp else nullcontext():
                    _, loss = forward(xb, yb)
                batch_sum=loss.detach() if batch_sum is None else batch_sum+loss.detach()
                scaler.scale(loss / accumulation).backward()
            check(stop_event)
            scaler.unscale_(optimizer)
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            scaler.step(optimizer); scaler.update()
            if scheduler: scheduler.step()
            completed = iteration + 1
            batch_loss=float(batch_sum/accumulation)
            if math.isfinite(batch_loss):
                record(ROOT,iteration=completed,run=run_id,batch=batch_loss)
            report(dict(kind="step",iteration=completed,done=completed-start_iter,total=config["max_iters"],loss=batch_loss))
            if device.type == "cuda": torch.cuda.synchronize(device)
            throttle(started, config, stop_event)
            check(stop_event)
            if (completed-start_iter) % interval == 0:
                target=candidate_path if quality_gate else checkpoint_path
                save(target,model,optimizer,completed,tokenizer,config,save_tokenizer=not quality_gate,extra={"parent_stamp":parent_stamp,"corpus_key":key} if quality_gate else None)
        check(stop_event)
        if completed==start_iter:return "Нет выполненных итераций; веса не изменены"
        accepted=commit(completed)
        if quality_gate and accepted: candidate_path.unlink(missing_ok=True)
        elif quality_gate: save(candidate_path,model,optimizer,completed,tokenizer,config,save_tokenizer=False,extra={"parent_stamp":parent_stamp,"corpus_key":key})
        return f"Веса сохранены: {completed-start_iter} итераций" if accepted else "Кандидат не прошёл контроль качества; сохранён в interrupted.pt; прежние веса сохранены"
    except (Cancelled, KeyboardInterrupt):
        return stopped()
    except MemoryError as exc:
        print(f"Остановка по лимиту памяти: {exc}")
        return stopped()

def save(path, model, optimizer, iteration, tokenizer, config, save_tokenizer=True, extra=None):
    temp = path.with_suffix(".tmp")
    from .native_optimization import canonical_state
    weights, adapted=canonical_state(model)
    torch.save({
        "model": weights, "optimizer": None if adapted else optimizer.state_dict(),
        "chars": tokenizer.chars, "iteration": iteration, "vocab_size": tokenizer.vocab_size, "config": config, **(extra or {})
    }, temp)
    os.replace(temp, path)
    if save_tokenizer: tokenizer.save(path.parent / "tokenizer.json")
    print(f"Checkpoint сохранён: {path}")

if __name__ == "__main__":
    main()
