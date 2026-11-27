from backend import web_search

def test_web_sources_mark_snippets_and_reject_invalid_urls(monkeypatch):
    class FakeSearch:
        def __init__(self,**kwargs): pass
        def text(self,query,max_results,backend):
            return [
                {'title':'Política','href':'https://example.com/source','body':'Extracto de ejemplo'},
                {'title':'No permitido','href':'javascript:alert(1)','body':'malo'},
                {'title':'Duplicado','href':'https://example.com/source','body':'igual'},
            ]
    monkeypatch.setattr(web_search,'DDGS',FakeSearch)
    result=web_search.search_public('consulta')
    assert len(result)==1
    assert 'no verificado' in result[0]['origin']
    assert result[0]['url']=='https://example.com/source'

def test_page_fetch_rejects_non_allowlisted_hosts(monkeypatch):
    def blocked(**kwargs): raise AssertionError('No se debería abrir conexión')
    monkeypatch.setattr(web_search.httpx,'Client',blocked)
    assert web_search.extract_public_page('http://127.0.0.1/secrets','test') is None
    assert web_search.extract_public_page('https://docs.python.org.evil.test/','test') is None
    assert web_search.extract_public_page('https://docs.python.org:444/','test') is None

def test_page_fetch_does_not_follow_redirects(monkeypatch):
    observed={}
    class Response:
        status_code=302
        headers={'content-type':'text/html'}
        def __enter__(self): return self
        def __exit__(self,*a): pass
    class Client:
        def __init__(self,**kwargs): observed.update(kwargs)
        def __enter__(self): return self
        def __exit__(self,*a): pass
        def stream(self,*a,**kw): return Response()
    monkeypatch.setattr(web_search.httpx,'Client',Client)
    assert web_search.extract_public_page('https://docs.python.org/somewhere','test') is None
    assert observed['follow_redirects'] is False


def test_search_falls_back_after_first_provider_fails(monkeypatch):
    tried=[]
    class FakeSearch:
        def __init__(self,**kwargs): pass
        def text(self,query,max_results,backend):
            tried.append(backend)
            if backend=='bing': raise RuntimeError('no disponible')
            return [{'title':'Resultado','href':'https://example.com/a','body':'Información de ejemplo'}]
    monkeypatch.setattr(web_search,'DDGS',FakeSearch)
    result=web_search.search_public('consulta')
    assert tried==['bing','duckduckgo']
    assert result[0]['search_engine']=='duckduckgo'
