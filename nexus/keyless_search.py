"""Keyless discovery: configured SearXNG or ordinary Edge Google search."""
import os, json, time, threading
from urllib.parse import urlencode, urlsplit, parse_qs
from urllib.request import Request, urlopen
_lock=threading.Lock(); _next=0

def searx(query,limit=8):
    base=os.environ.get('JARVIS_SEARXNG_URL','').rstrip('/')
    if not base: return []
    if urlsplit(base).scheme not in ('http','https'): raise ValueError('Invalid SearXNG URL')
    with urlopen(Request(base+'/search?'+urlencode({'q':query,'format':'json','language':'ru'}),headers={'User-Agent':'Jarvis Research/1.0'}),timeout=8) as r:
        obj=json.loads(r.read(1000000))
    return [[x['url'],x.get('title',''),x.get('content','')] for x in obj.get('results',[]) if urlsplit(x.get('url','')).scheme=='https'][:limit]

def google(query,limit=8):
    global _next
    if not _lock.acquire(False): return []
    try:
        if time.monotonic()<_next:return []
        _next=time.monotonic()+60
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser=p.chromium.launch(channel='msedge',headless=True,chromium_sandbox=True,timeout=8000)
            try:
                page=browser.new_page(); page.set_default_timeout(3000)
                page.goto('https://www.google.com/search?'+urlencode({'q':query,'hl':'ru'}),wait_until='domcontentloaded',timeout=10000)
                if '/sorry/' in page.url or page.locator('iframe[src*="recaptcha"], form#captcha-form').count():
                    _next=time.monotonic()+900; return []
                rows=[]; seen=set()
                for a in page.locator('a:has(h3)').all()[:30]:
                    u=a.get_attribute('href') or ''; title=a.locator('h3').inner_text()
                    if u.startswith('/url?'):u=parse_qs(urlsplit(u).query).get('q',[''])[0]
                    host=urlsplit(u).hostname or ''
                    if urlsplit(u).scheme!='https' or not host or host=='google.com' or host.endswith('.google.com') or u in seen:continue
                    seen.add(u); rows.append([u,title,''])
                    if len(rows)>=limit:break
                return rows
            finally:browser.close()
    finally:_lock.release()
