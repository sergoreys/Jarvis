"""Download only explicitly approved public HTTPS hosts, with robots checks."""
import os, socket, ipaddress, re
from urllib.parse import urlparse
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.robotparser import RobotFileParser
from html.parser import HTMLParser

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None

def approved(url):
    p=urlparse(url); hosts={x.strip().lower() for x in os.environ.get('NEXUS_APPROVED_HOSTS','').split(',') if x.strip()}
    return p.scheme=='https' and p.hostname in hosts and not p.username and not p.password and p.port in (None,443)

def get(url):
    if not approved(url): raise ValueError('Домен не разрешён')
    host=urlparse(url).hostname
    if not all(ipaddress.ip_address(a[4][0]).is_global for a in socket.getaddrinfo(host,443,type=socket.SOCK_STREAM)):
        raise ValueError('Только публичные адреса')
    with build_opener(NoRedirect()).open(Request(url,headers={'User-Agent':'NexusAIStudio'}),timeout=8) as r:
        raw=r.read(2_000_001)
        if len(raw)>2_000_000: raise ValueError('Слишком большой документ')
        return raw.decode(r.headers.get_content_charset() or 'utf-8',errors='replace')

class Article(HTMLParser):
    def __init__(self): super().__init__(); self.depth=0; self.skip=0; self.parts=[]; self.title=[]; self.in_title=False
    def handle_starttag(self,tag,attrs):
        if tag in ('article','main'): self.depth+=1
        if tag in ('script','style','nav','footer','header','aside'): self.skip+=1
        if tag=='title': self.in_title=True
    def handle_endtag(self,tag):
        if tag in ('article','main'): self.depth=max(0,self.depth-1)
        if tag in ('script','style','nav','footer','header','aside'): self.skip=max(0,self.skip-1)
        if tag=='title': self.in_title=False
    def handle_data(self,data):
        if self.in_title:self.title.append(data)
        if self.depth and not self.skip and data.strip():self.parts.append(data.strip())

def download(url):
    p=urlparse(url); robots=RobotFileParser(); robots.parse(get('https://'+p.hostname+'/robots.txt').splitlines())
    if not robots.can_fetch('NexusAIStudio',url): raise ValueError('robots.txt запрещает загрузку')
    parser=Article(); parser.feed(get(url)); body='\n'.join(parser.parts)[:24000]
    if len(body)<1000: raise ValueError('Недостаточно текста в article/main')
    return ' '.join(parser.title).strip(),body
