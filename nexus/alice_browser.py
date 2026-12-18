"""Experimental, opt-in browser adapter. Responses stay outside training corpus until reviewed."""
import json, time, threading, uuid, os, datetime
from pathlib import Path
from urllib.parse import urlparse
from .teacher_engine import prompt, parse
from .cancellation import check
_lock=threading.Lock()
_next=0.0
URL='https://alice.yandex.ru/'

def extract_rows(raw):
    # Code blocks may include toolbar text or markdown fences.
    if len(raw)>500000: return None
    from .json_import import repair
    raw=repair(raw)
    decoder=json.JSONDecoder()
    for i,c in enumerate(raw):
        if c!='[': continue
        try:
            value,_=decoder.raw_decode(raw[i:])
            return parse(json.dumps(value,ensure_ascii=False))
        except (ValueError,TypeError): continue
    return None

def collect(root, topic, count, permitted=False, stop=None, input_selector='textarea, [contenteditable="true"]', answer_selector='[data-message-author-role="assistant"], [data-role="assistant"]', report=None, custom_prompt=None):
    global _next
    if not permitted: raise ValueError('Подтвердите разрешение сервиса на автоматизацию и использование ответов.')
    root=Path(root); root.mkdir(parents=True,exist_ok=True)
    def log(message):
        with (root/'alice_diagnostics.log').open('a',encoding='utf-8') as f:
            f.write(datetime.datetime.now().isoformat(timespec='seconds')+' '+message+'\n')
        if report: report(message)
    question=custom_prompt if custom_prompt is not None else prompt(topic,count)
    check(stop)
    if not _lock.acquire(False): raise RuntimeError('Алиса уже занята')
    try:
        if time.monotonic()<_next: raise RuntimeError('Пауза между запросами Алисы (60 секунд)')
        _next=time.monotonic()+60
        from playwright.sync_api import sync_playwright
        log('Алиса: запуск Edge')
        with sync_playwright() as p:
            ctx=p.chromium.launch_persistent_context(str(root/'alice_browser_profile'),channel='msedge',headless=False,chromium_sandbox=True,timeout=10000)
            try:
                page=ctx.pages[0] if ctx.pages else ctx.new_page()
                page.set_default_timeout(2000)
                page.goto(URL,wait_until='domcontentloaded',timeout=15000)
                deadline=time.monotonic()+120
                def guard():
                    check(stop)
                    u=urlparse(page.url)
                    if 'captcha' in page.url.lower() or page.locator('input[name="rep"]').count(): raise RuntimeError('CAPTCHA: остановлено, обход не выполняется')
                    return u.scheme=='https' and u.hostname=='alice.yandex.ru'
                while time.monotonic()<deadline:
                    if guard() and page.locator(input_selector).count()==1 and page.locator(input_selector).is_visible(): break
                    time.sleep(.5)
                else: raise TimeoutError('Войдите вручную или уточните селектор поля ввода')
                selectors=answer_selector+', pre, code'
                def candidates():
                    return [x.strip() for x in page.locator(selectors).all_text_contents() if x.strip()]
                before=set(candidates())
                log('Алиса: поле ввода найдено')
                page.locator(input_selector).fill(question)
                check(stop); page.locator(input_selector).press('Enter')
                log('Алиса: запрос отправлен; ожидание JSON')
                deadline=time.monotonic()+180; last=''; stable=0
                while time.monotonic()<deadline:
                    if not guard(): raise RuntimeError('Страница Алисы изменилась')
                    rows=None
                    for raw in reversed(candidates()):
                        if raw not in before:
                            rows=extract_rows(raw)
                            if rows: break
                    if rows:
                        canonical=json.dumps(rows,ensure_ascii=False)
                        stable=stable+1 if canonical==last else 0
                        last=canonical
                        if stable>=5:
                            check(stop)
                            folder=root/'alice_pending'; folder.mkdir(parents=True,exist_ok=True)
                            path=folder/(uuid.uuid4().hex+'.json')
                            tmp=path.with_suffix('.tmp')
                            tmp.write_text(json.dumps([dict(question=q,answer=a) for q,a in rows],ensure_ascii=False,indent=2),encoding='utf-8')
                            os.replace(tmp,path)
                            log(f'Алиса: сохранено {len(rows)} примеров для проверки: {path.name}')
                            return path
                    else: stable=0; last=''
                    time.sleep(1)
                raise TimeoutError('Не получен новый корректный JSON-ответ; проверьте селектор ответа')
            finally: ctx.close()
    except Exception as exc:
        _next=max(_next,time.monotonic()+900)
        log(f"Алиса: {type(exc).__name__}: {exc}")
        raise
    finally: _lock.release()

def verify_connection(root,stop=None,report=None):
    """Open the existing teacher profile for user login/verification; send no prompt."""
    from playwright.sync_api import sync_playwright
    from .browser_engine import challenged
    check(stop)
    if not _lock.acquire(False): raise RuntimeError('Алиса уже занята')
    try:
        with sync_playwright() as p:
            ctx=p.chromium.launch_persistent_context(str(Path(root)/'alice_browser_profile'),channel='msedge',headless=False,chromium_sandbox=True,timeout=10000)
            try:
                page=ctx.pages[0] if ctx.pages else ctx.new_page()
                page.goto(URL,wait_until='domcontentloaded',timeout=15000)
                if report: report('Алиса: при необходимости войдите и пройдите проверку вручную')
                deadline=time.monotonic()+120
                while time.monotonic()<deadline:
                    check(stop)
                    if not challenged(page) and urlparse(page.url).hostname=='alice.yandex.ru' and page.locator('textarea, [contenteditable="true"]').count()==1:
                        return 'Алиса: поле ввода найдено; запрос не отправлялся.'
                    time.sleep(.5)
                raise TimeoutError('Алиса: поле ввода не найдено за 120 секунд')
            finally: ctx.close()
    finally: _lock.release()
