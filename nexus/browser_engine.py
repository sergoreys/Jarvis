"""Persistent Edge profile; manual verification only, never CAPTCHA bypass."""
import os, time, threading
from urllib.parse import urlencode, urlparse
from .cancellation import check
_lock=threading.Lock()
_next=0.0
INTERVAL=60
COOLDOWN=900

def challenged(page):
    return 'captcha' in page.url.lower() or bool(page.locator('input[name="rep"]').count())

def search(query,limit=8,stop=None,manual=False,report=None):
    global _next
    report=report or (lambda s:None)
    check(stop)
    if not _lock.acquire(False): raise RuntimeError('Браузер занят')
    try:
        if not manual and time.monotonic()<_next: raise RuntimeError(f'Пауза Яндекса: ещё {int(_next-time.monotonic())+1} сек.')
        from playwright.sync_api import sync_playwright
        from .runtime import APP_HOME
        _next=time.monotonic()+INTERVAL
        with sync_playwright() as p:
            ctx=p.chromium.launch_persistent_context(str(APP_HOME/'yandex_browser_profile'),channel='msedge',headless=not manual and os.environ.get('NEXUS_BROWSER_VISIBLE')!='1',chromium_sandbox=True,timeout=8000)
            try:
                page=ctx.pages[0] if ctx.pages else ctx.new_page()
                page.set_default_timeout(4000)
                check(stop)
                page.goto('https://yandex.ru/search/?'+urlencode({'text':query}),wait_until='domcontentloaded',timeout=10000)
                check(stop)
                if challenged(page):
                    _next=time.monotonic()+COOLDOWN
                    if not manual: raise RuntimeError('Яндекс требует ручной проверки; пауза 15 минут. Откройте проверку подключения в самообучении')
                    report('Яндекс: пройдите проверку вручную в Edge (до 120 секунд)')
                    deadline=time.monotonic()+120
                    while challenged(page):
                        check(stop)
                        if time.monotonic()>=deadline: raise TimeoutError('Ручная проверка не завершена')
                        time.sleep(.5)
                    report('Яндекс: ручная проверка завершена')
                    _next=time.monotonic()+INTERVAL
                rows=[]; seen=set()
                for a in page.locator('li.serp-item a.OrganicTitle-Link, a.OrganicTitle-Link, h2 a').all()[:80]:
                    check(stop)
                    u=a.get_attribute('href') or ''; title=a.inner_text(timeout=1000).strip()
                    host=urlparse(u).hostname or ''
                    if urlparse(u).scheme!='https' or not host or host.endswith(('yandex.ru','ya.ru','yandex.com')) or not title or u in seen: continue
                    seen.add(u); rows.append([u,title,''])
                    if len(rows)>=limit: break
                if not rows: raise RuntimeError('Яндекс не вернул доступных результатов')
                return rows
            finally: ctx.close()
    finally: _lock.release()
