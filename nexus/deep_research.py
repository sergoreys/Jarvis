"""Bounded public HTML retrieval; no redirects, proxies, cookies or credentials."""
import http.client, ipaddress, socket, ssl
from html.parser import HTMLParser
from urllib.parse import urlsplit, urljoin, urldefrag

class Text(HTMLParser):
    def __init__(self):
        super().__init__(); self.skip=0; self.parts=[]
    def handle_starttag(self,tag,attrs):
        if tag in ('script','style','noscript','template'): self.skip+=1
    def handle_endtag(self,tag):
        if tag in ('script','style','noscript','template'): self.skip=max(0,self.skip-1)
    def handle_data(self,data):
        if not self.skip and data.strip(): self.parts.append(' '.join(data.split()))

def public_address(host,port):
    addresses=socket.getaddrinfo(host,port,type=socket.SOCK_STREAM)
    if not addresses or any(not ipaddress.ip_address(a[4][0]).is_global for a in addresses):
        raise ValueError('Непубличный адрес')
    return addresses[0][4][0]

def fetch_page(url):
    p=urlsplit(url)
    if p.scheme not in ('http','https') or not p.hostname or p.username or p.password or p.port not in (None,80 if p.scheme=='http' else 443): raise ValueError('Недопустимый URL')
    port=443 if p.scheme=='https' else 80
    ip=public_address(p.hostname,port)
    conn=(http.client.HTTPSConnection if p.scheme=='https' else http.client.HTTPConnection)(p.hostname,port,timeout=5)
    # Pin the validated IP, preserving TLS hostname verification.
    conn._create_connection=lambda address,timeout,source_address: socket.create_connection((ip,port),timeout,source_address)
    try:
        conn.request('GET',(p.path or '/')+('?' + p.query if p.query else ''),headers={'User-Agent':'NEXUS Research/1.0','Accept':'text/html,text/plain','Accept-Encoding':'identity'})
        r=conn.getresponse()
        if r.status!=200 or r.getheader('Content-Encoding','identity')!='identity': return ('', [])
        kind=r.headers.get_content_type()
        if kind not in ('text/html','text/plain'): return ('', [])
        raw=r.read(300001)
        text=raw[:300000].decode(r.headers.get_content_charset() or 'utf-8','replace')
        links=[]
        if kind=='text/html':
            parser=Links(url); parser.feed(text); links=parser.links
            try:
                import trafilatura
                extracted=trafilatura.extract(text, include_comments=False, include_tables=True)
            except Exception: extracted=None
            if extracted: text=extracted
            else:
                parser=Text(); parser.feed(text); text=' '.join(parser.parts)
        return text[:2400], links
    finally: conn.close()

class Links(HTMLParser):
    def __init__(self, base):
        super().__init__(); self.base=base; self.links=[]
    def handle_starttag(self, tag, attrs):
        if tag!='a' or len(self.links)>=20: return
        href=dict(attrs).get('href')
        if not href: return
        try:
            url=urldefrag(urljoin(self.base,href))[0]; p=urlsplit(url)
            if p.scheme=='https' and p.hostname==urlsplit(self.base).hostname and not p.username and not p.query and len(url)<1000 and url!=self.base and url not in self.links: self.links.append(url)
        except ValueError: pass

def fetch(url):
    return fetch_page(url)[0]
