"""Cancellable discovery of open Wikimedia materials with per-host backoff."""
import json, hashlib, time
from urllib.error import HTTPError
from urllib.parse import urlparse, unquote, urlencode
from urllib.request import Request, urlopen
from .corpus import name
from .cancellation import Cancelled, check, network_call
from .websearch import search_yandex, yandex_configured
from .browser_engine import search as browser_search
from .open_materials import approved, download
from .internet_engine import next_query, record
from .dataset_clean import clean_text

HOSTS=('ru.wikipedia.org','ru.wikibooks.org','en.wikipedia.org','en.wikibooks.org','ru.wikisource.org','en.wikisource.org','ru.wikiversity.org','en.wikiversity.org')
COOLDOWN={}
TOPIC_ALIASES={'общие знания':'Наука'}
def api(host,**params):
    if host not in HOSTS: raise ValueError('Неподдерживаемый источник')
    url='https://'+host+'/w/api.php?'+urlencode(dict(format='json',**params))
    with urlopen(Request(url,headers={'User-Agent':'NexusAIStudio/5.2.3 educational client'}),timeout=8) as r:
        return json.loads(r.read(2000000))

def call_api(host,stop,**params):
    check(stop)
    # Wikimedia requests are spaced even across consecutive pages.
    if stop.wait(.8): raise Cancelled()
    try:
        return network_call(lambda:api(host,**params),stop,timeout=10)
    except Cancelled: raise
    except Exception as exc:
        delay=90
        if isinstance(exc,HTTPError) and exc.code==429:
            retry=exc.headers.get('Retry-After','') if exc.headers else ''
            delay=max(300,int(retry)) if retry.isdigit() else 300
        COOLDOWN[host]=time.monotonic()+delay
        raise

def available(host):
    return time.monotonic()>=COOLDOWN.get(host,0)

def collect(topic,directory,store,stop,report=lambda s:None):
    """Stop promptly during network waits; only the owning worker saves files."""
    legacy=directory; directory=directory/'self_learning'; directory.mkdir(parents=True,exist_ok=True)
    count=0; candidates=[]; attempts=0; sources=0; failures=0
    report('Поиск материалов: '+topic)
    try:
        check(stop)
        query=next_query(legacy,TOPIC_ALIASES.get(topic.strip().lower(),topic))
        report('Запрос: '+query)
        report('Яндекс: обычный браузерный поиск')
        try:
            rows=network_call(lambda:browser_search(query,8,stop),stop,timeout=25)
            record(legacy,topic,query,'Яндекс браузер','результаты',len(rows))
            for url,title,_ in rows:
                p=urlparse(url)
                if p.hostname in HOSTS and p.path.startswith('/wiki/'):
                    candidates.append((p.hostname,unquote(p.path[6:]).replace('_',' ')))
                elif approved(url) and count<3:
                    try:
                        heading,body=network_call(lambda:download(url),stop,timeout=20)
                        cleaned=clean_text(body)
                        if len(cleaned)<1000: continue
                        key=hashlib.sha256(' '.join(cleaned.split()).encode()).hexdigest(); target=directory/name(heading or title,key)
                        if any(directory.glob('* — '+key[:12]+'.txt')): continue
                        check(stop)
                        tmp=target.with_suffix('.tmp')
                        try:
                            text=f'{heading or title}\nИсточник: {url}\n\n{body}'
                            tmp.write_text(text,encoding='utf-8'); store.add(url,text); tmp.replace(target)
                        finally: tmp.unlink(missing_ok=True)
                        count+=1; report('Добавлен разрешённый источник: '+(heading or title))
                    except Cancelled: raise
                    except Exception as exc: report('Источник пропущен: '+str(exc))
                else:
                    report('Найден внешний источник (лицензия не проверена): '+title+' — '+url)
        except Cancelled: raise
        except Exception as exc:
            record(legacy,topic,query,'Яндекс браузер','недоступен')
            report('Браузерный поиск недоступен: '+str(exc)+'; прямой поиск по источникам.')
        from .google_search import configured as google_configured, search as google_search
        if google_configured():
            try:
                rows=network_call(lambda:google_search(query,8),stop,timeout=15)
                record(legacy,topic,query,"Google / SerpAPI","результаты",len(rows))
                for url,title,_ in rows:
                    p=urlparse(url)
                    if p.hostname in HOSTS and p.path.startswith("/wiki/"): candidates.append((p.hostname,unquote(p.path[6:]).replace("_"," ")))
            except Cancelled: raise
            except Exception: report("Google недоступен; продолжаем по резервным источникам")
        if yandex_configured():
            report('Яндекс: поиск открытых материалов')
            try:
                for url,_,_ in network_call(lambda:search_yandex(query+' site:wikipedia.org OR site:wikibooks.org OR site:wikisource.org OR site:wikiversity.org',8),stop,timeout=10):
                    p=urlparse(url)
                    if p.hostname in HOSTS and p.path.startswith('/wiki/'):
                        candidates.append((p.hostname,unquote(p.path[6:]).replace('_',' ')))
                if not candidates: report('Яндекс не нашёл подходящих страниц; прямой поиск по источникам.')
            except Cancelled: raise
            except Exception:
                report('Яндекс временно недоступен; прямой поиск по источникам.')
        elif count<3 and not candidates:
            report('Резерв: прямой поиск по открытым источникам.')
        from .russian_search import discover
        for url,title,_ in discover(legacy,topic,query,stop,report):
            p=urlparse(url)
            if p.hostname in HOSTS and p.path.startswith('/wiki/'):
                candidates.append((p.hostname,unquote(p.path[6:]).replace('_',' ')))
            else:
                report('Дополнительный результат: '+title+' — '+url)
        rotation=int(hashlib.sha256(query.encode()).hexdigest()[:8],16)%len(HOSTS)
        seen=set()
        existing={p.name for p in directory.glob('*.txt')}
        existing_keys={p.rsplit(' — ',1)[-1] for p in existing if ' — ' in p}
        def fetch(host,title):
            nonlocal count,attempts,failures
            if (host,title) in seen or not available(host) or attempts>=12 or count>=3:return
            check(stop); seen.add((host,title)); attempts+=1
            try:
                pages=call_api(host,stop,action='query',prop='extracts|info',inprop='url',explaintext=1,exchars=24000,titles=title,redirects=1)['query']['pages']
                p=next(iter(pages.values())); body=p.get('extract','').strip()
                if len(body)<1000 or p.get('ns')!=0: return
                url=p.get('fullurl','https://'+host+'/?curid='+str(p['pageid']))
                key=hashlib.sha256((host+':'+str(p['pageid'])).encode()).hexdigest()[:24]; target=directory/name(p['title'],key)
                if target.exists() or key[:12]+'.txt' in existing_keys or (legacy/f'auto_web_{key}.txt').exists() or (host=='ru.wikipedia.org' and (legacy/f"auto_wiki_{p['pageid']}.txt").exists()):return
                check(stop)
                text=f"{p['title']}\nИсточник: {url}\nУсловия использования и авторы: на странице источника.\n\n{body}"
                # Commit a complete document, never a partial file.
                tmp=target.with_suffix('.tmp')
                try:
                    tmp.write_text(text,encoding='utf-8'); store.add(url,text); tmp.replace(target)
                finally:
                    tmp.unlink(missing_ok=True)
                count+=1; existing_keys.add(key[:12]+'.txt'); report('Добавлен: '+p['title'])
            except Cancelled: raise
            except Exception as exc:
                failures+=1;report(f'{host}: источник пропущен ({exc})')
        for host,title in dict.fromkeys(candidates):
            fetch(host,title)
        for host in HOSTS[rotation:]+HOSTS[:rotation]:
            check(stop)
            if count>=3 or attempts>=12:break
            if not available(host):
                report(host+': пауза после сбоя или ограничения запросов');continue
            try:
                report('Поиск: '+host)
                record(legacy,topic,query,host,'резервный запрос')
                hits=call_api(host,stop,action='query',list='search',srsearch=TOPIC_ALIASES.get(topic.strip().lower(),topic),srlimit=8)['query']['search']
                sources+=1
                for hit in hits:
                    check(stop)
                    fetch(host,hit['title'])
                    if count>=3 or attempts>=12 or not available(host):break
            except Cancelled: raise
            except Exception as exc:
                failures+=1; report(host+': недоступен ('+str(exc)+')')
        if count==0:
            if failures or sources==0: report('Новые материалы не получены. Сохранённые знания доступны; повторный поиск позже.')
            else: report('Новых материалов нет: страницы уже сохранены или недостаточно текста.')
        record(legacy,topic,query,'Цикл','завершён',count)
        return count
    except Cancelled:
        report('Поиск остановлен; поздние ответы сети не будут сохранены.')
        return count
