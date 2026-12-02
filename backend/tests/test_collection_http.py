from types import SimpleNamespace
import requests
import pytest
from backend.app.collection.http import PublicHttpClient,FetchError
from backend.app.collection.parsers import document_parts,listing_hints,resources

class Response:
    def __init__(self,status=200,body=b'',headers=None):
        self.status_code=status;self.body=body;self.headers=headers or {}
    def __enter__(self):return self
    def __exit__(self,*args):pass
    def iter_content(self,_):yield self.body

class Session:
    def __init__(self,responses):self.responses=iter(responses);self.headers={};self.calls=[]
    def get(self,url,**kwargs):
        self.calls.append((url,kwargs));value=next(self.responses)
        if isinstance(value,Exception):raise value
        return value
    def close(self):pass

def test_robots_restrictions_and_business_query():
    session=Session([Response(body=b'User-agent: *\nDisallow: /private\n')])
    client=PublicHttpClient(['teta.ncet.edu.cn'],interval=0,session=session)
    with pytest.raises(FetchError,match='robots'):client.fetch('https://teta.ncet.edu.cn/private?id=1')
    assert len(session.calls)==1

def test_retry_timeout_redirect_boundary_and_etag(monkeypatch):
    sleeps=[];monkeypatch.setattr('backend.app.collection.http.time.sleep',sleeps.append)
    session=Session([requests.ReadTimeout(),Response(503),Response(302,headers={'Location':'http://www.moe.gov.cn/article?id=1'}),Response(body=b'official')])
    client=PublicHttpClient(['www.moe.gov.cn'],interval=0,session=session)
    response=client._request('https://www.moe.gov.cn/article?id=1')
    assert response.body==b'official' and 'id=1' in response.url and client.warnings and len(sleeps)==2
    session=Session([Response(302,headers={'Location':'https://127.0.0.1/private'})])
    with pytest.raises(FetchError):PublicHttpClient(['www.moe.gov.cn'],interval=0,session=session)._request('https://www.moe.gov.cn/article')
    session=Session([Response(304)])
    response=PublicHttpClient(['www.moe.gov.cn'],interval=0,session=session)._request('https://www.moe.gov.cn/article',{'If-None-Match':'"one"'})
    assert response.status==304 and session.calls[0][1]['headers']['If-None-Match']=='"one"'

def test_pdf_only_training_listing_is_explicitly_metadata_only():
    source=SimpleNamespace(hosts=['teta.ncet.edu.cn'])
    hints=listing_hints('<ul><li><a href="showBulletin.do?id=one">关于举办教师人工智能教学研修班的通知</a><p>面向中小学教师，关注数字素养。</p></li></ul>'.encode(),'https://teta.ncet.edu.cn/list',source)
    html=('<html><title>全国教师网络研修平台</title><body><p>公开公告信息；本测试只有PDF附件链接。此处导航文字不作为培训正文，不推测对象、日期、学时或费用。</p><iframe src="https://example.invalid/view?furl=https://res.teta.ncet.edu.cn/one.pdf"></iframe></body></html>').encode()
    parts=document_parts(html)
    assert parts['metadata']['attachments'][0]['url']=='https://res.teta.ncet.edu.cn/one.pdf'
    hint=next(iter(hints.values()));parts['title']=hint['title'];parts['text']=hint['summary']
    data=resources(parts,'training','CN')
    assert data['hours'] is None and data['fee'] is None and data['valid_until'] is None

def test_stream_read_failure_retries_but_payload_size_is_bounded(monkeypatch):
    monkeypatch.setattr('backend.app.collection.http.time.sleep',lambda _:None)
    class BrokenBody(Response):
        def iter_content(self,_):
            raise requests.ConnectionError('read stopped')
            yield b''
    session=Session([BrokenBody(),Response(body=b'complete')])
    client=PublicHttpClient(['www.moe.gov.cn'],interval=0,session=session)
    assert client._request('https://www.moe.gov.cn/one').body==b'complete'
    assert len(session.calls)==2
    session=Session([Response(headers={'Content-Length':str(9*1024*1024)})])
    with pytest.raises(FetchError,match='8MB'):
        PublicHttpClient(['www.moe.gov.cn'],interval=0,session=session)._request('https://www.moe.gov.cn/one')

def test_official_meta_directory_navigation_keeps_url_base():
    session=Session([Response(404),Response(body=b'<meta http-equiv="refresh" content="0.1;url=./fzgb/">'),Response(body=b'<html><a href="./2026/article.html">2026</a></html>')])
    client=PublicHttpClient(['stats.hainan.gov.cn'],interval=0,session=session)
    result=client.fetch('https://stats.hainan.gov.cn/tjj/tjgb/')
    assert result.url=='https://stats.hainan.gov.cn/tjj/tjgb/fzgb/'
    assert client.warnings and len(session.calls)==3

def test_hainan_iframe_and_annual_catalog_are_bounded_and_official():
    from backend.app.collection.parsers import discover_directories
    source=SimpleNamespace(id='hainan_statistics',hosts=['stats.hainan.gov.cn'])
    html='<iframe src="./2023_88252/18gb_list.html"></iframe><a href="../2023_87039/18gb_list.html">2024</a><a href="https://evil.invalid/x/gb_list.html">2025</a><a href="./old/gb_list.html">2022</a>'
    links=discover_directories(html.encode(),'https://stats.hainan.gov.cn/tjj/tjgb/fzgb/',source)
    assert len(links)==2 and all(x.startswith('https://stats.hainan.gov.cn/') for x in links)
