"""Búsqueda pública; lectura limitada a dominios de documentación conocidos."""
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import urlsplit
import re
import httpx
from ddgs import DDGS

ALLOWED_HOSTS = {'www.zendesk.com','support.zendesk.com','developer.zendesk.com','learn.microsoft.com','docs.aws.amazon.com','cloud.google.com','docs.python.org'}
MAX_BYTES = 600_000

class TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__(); self.hidden=0; self.parts=[]
    def handle_starttag(self, tag, attrs):
        if tag in {'script','style','nav','footer','header','noscript'}: self.hidden+=1
    def handle_endtag(self, tag):
        if tag in {'script','style','nav','footer','header','noscript'} and self.hidden: self.hidden-=1
    def handle_data(self, data):
        if not self.hidden and len(data.strip()) >= 25: self.parts.append(' '.join(data.split()))

def extract_public_page(url: str, query: str):
    """Return an excerpt only for fixed allowlisted hosts; never follow redirects."""
    parsed=urlsplit(url)
    if parsed.scheme != 'https' or parsed.hostname not in ALLOWED_HOSTS or parsed.username or parsed.password:
        return None
    try:
        if parsed.port not in (None,443): return None
    except ValueError: return None
    headers={'User-Agent':'AgenticProposalLab/0.1 (educational research)'}
    try:
        with httpx.Client(timeout=6,follow_redirects=False,headers=headers,trust_env=False) as client:
            with client.stream('GET',url) as response:
                if response.status_code != 200 or 'text/html' not in response.headers.get('content-type','').lower(): return None
                data=bytearray()
                for chunk in response.iter_bytes():
                    data.extend(chunk)
                    if len(data)>MAX_BYTES: return None
        parser=TextExtractor(); parser.feed(data.decode('utf-8',errors='replace'))
        words={x.lower() for x in re.findall(r'\w+',query) if len(x)>3}
        candidates=[p for p in parser.parts if len(p)>=50]
        if not candidates: return None
        ranked=sorted(candidates,key=lambda p:sum(w in p.lower() for w in words),reverse=True)
        return ranked[0][:1200]
    except (httpx.HTTPError,ValueError,UnicodeError): return None

def search_public(query: str) -> list[dict]:
    if not query.strip(): return []
    rows=[]
    engine_used=None
    for engine in ('bing','duckduckgo','brave'):
        try:
            rows=DDGS(timeout=6).text(query[:250],max_results=4,backend=engine)
            if rows:
                engine_used=engine
                break
        except Exception:
            continue
    if not rows: return []
    timestamp=datetime.now(timezone.utc).isoformat(timespec='seconds')
    sources=[]; seen=set(); checked=0
    for row in rows:
        url=row.get('href',''); parsed=urlsplit(url)
        if parsed.scheme not in ('https','http') or not parsed.hostname or parsed.username or parsed.password or url in seen: continue
        body=(row.get('body') or '').strip()[:1200]; title=(row.get('title') or '').strip()[:250]
        if not body or not title: continue
        seen.add(url)
        origin='extracto de buscador; contenido de destino no verificado'
        if checked < 2 and parsed.hostname in ALLOWED_HOSTS:
            checked+=1
            excerpt=extract_public_page(url,query)
            if excerpt:
                body=excerpt
                origin='texto obtenido de página pública; respaldo de afirmaciones pendiente de revisión'
        sources.append({'id':f'WEB-{len(sources)+1:02d}','title':title,'text':body,'url':url,'version':timestamp,'origin':origin,'search_engine':engine_used})
    return sources

