from urllib.parse import urlsplit

def verified_hosts(sources, quotes):
    texts={s['url']:' '.join(s.get('text','').split()) for s in sources}
    hosts=set()
    if not isinstance(quotes,list):return hosts
    for row in quotes[:12]:
        if not isinstance(row,dict):continue
        url=row.get('url'); quote=row.get('quote')
        if not isinstance(url,str) or not isinstance(quote,str):continue
        q=' '.join(quote.split())
        if len(q)>=30 and q in texts.get(url,''):
            host=urlsplit(url).hostname
            if host:hosts.add(host.removeprefix('www.'))
    return hosts
