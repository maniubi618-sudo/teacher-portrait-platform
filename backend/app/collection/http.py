import hashlib
import time
from dataclasses import dataclass
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode, urljoin
from urllib.robotparser import RobotFileParser
import requests
from bs4 import BeautifulSoup
from pathlib import Path
from contextlib import nullcontext

USER_AGENT="TeacherPortraitResearchCollector/1.0"
_LAST_REQUEST={}
class FetchError(Exception):
    def __init__(self,message,status=None):
        super().__init__(message);self.status=status

def canonical_url(url,hosts):
    parts=urlsplit(url)
    if parts.scheme!="https" or parts.hostname not in hosts or parts.username or parts.password or parts.port not in (None,443):
        raise FetchError("链接不属于登记的HTTPS官方来源")
    query=urlencode([(k,v) for k,v in parse_qsl(parts.query,keep_blank_values=True) if not k.lower().startswith("utm_") and k.lower() not in ("spm","from")])
    return urlunsplit(("https",parts.hostname,parts.path or "/",query,""))

@dataclass
class FetchResult:
    url:str
    status:int
    body:bytes
    headers:dict
    path:str|None=None

def transport_url(url,hosts):
    # 仅允许已登记官方站点的公开HTTP重定向；入口和规范标识仍为HTTPS。
    parts=urlsplit(url)
    checked=canonical_url(urlunsplit(("https",parts.netloc,parts.path,parts.query,parts.fragment)),hosts)
    if parts.scheme not in ("http","https"):raise FetchError("重定向协议无效")
    return checked.replace("https://","http://",1) if parts.scheme=="http" else checked

class PublicHttpClient:
    def __init__(self,hosts,heartbeat=None,interval=2,session=None,max_bytes=8*1024*1024):
        self.hosts=hosts;self.heartbeat=heartbeat or (lambda:None);self.interval=interval
        self.max_bytes=max_bytes
        self.session=session or requests.Session()
        self.session.headers.update({"User-Agent":USER_AGENT,"Accept":"text/html,application/xhtml+xml,text/plain;q=0.9"})
        self.robot_cache={};self.warnings=[]
    def close(self):self.session.close()
    def _request(self,url,conditional=None,destination=None):
        url=canonical_url(url,self.hosts)
        for redirect in range(5):
            for attempt in range(3):
                host=urlsplit(url).hostname
                delay=self.interval-(time.monotonic()-_LAST_REQUEST.get(host,0))
                if delay>0: self.heartbeat();time.sleep(delay)
                self.heartbeat();_LAST_REQUEST[host]=time.monotonic()
                try:
                    response=self.session.get(url,headers=conditional or {},timeout=(5,20),allow_redirects=False,stream=True)
                except requests.RequestException as exc:
                    if attempt==2:raise FetchError("连接或读取失败："+type(exc).__name__)
                    time.sleep(2**attempt);continue
                with response:
                    status=response.status_code
                    if status in (429,500,502,503,504) and attempt<2:
                        try:delay=min(60,max(1,float(response.headers.get("Retry-After",2**attempt))))
                        except ValueError:delay=2**attempt
                        self.heartbeat();time.sleep(delay);continue
                    if status in (301,302,303,307,308):
                        url=transport_url(urljoin(url,response.headers.get("Location","")),self.hosts)
                        rules=self.robot_cache.get("https://"+urlsplit(url).hostname)
                        if rules and not rules.can_fetch(USER_AGENT,url):raise FetchError("站点robots不允许重定向路径",403)
                        if url.startswith("http://"):self.warnings.append("官方来源重定向到同域公开HTTP页面："+url)
                        conditional=None;break
                    if status==304:return FetchResult(url,status,b"",dict(response.headers))
                    if status>=400:raise FetchError("来源返回HTTP "+str(status),status)
                    try:length=int(response.headers.get("Content-Length","0") or 0)
                    except ValueError:length=0
                    if length>self.max_bytes:raise FetchError("页面超过"+str(self.max_bytes//1024//1024)+"MB限制")
                    parts=[];total=0
                    try:
                        with (Path(destination).open('wb') if destination else nullcontext()) as output:
                            for part in response.iter_content(65536):
                                total+=len(part)
                                if total>self.max_bytes:raise FetchError("页面解压后超过"+str(self.max_bytes//1024//1024)+"MB限制")
                                if output:output.write(part)
                                else:parts.append(part)
                    except requests.RequestException as exc:
                        if attempt==2:raise FetchError("正文读取失败："+type(exc).__name__)
                        self.heartbeat();time.sleep(2**attempt);continue
                    self.heartbeat()
                    return FetchResult(url,status,b"".join(parts),dict(response.headers),str(destination) if destination else None)
            else:continue
            # redirect分支从内部循环退出后，校验后的目标继续请求。
        raise FetchError("重定向次数过多")
    def _robots(self,url):
        origin="https://"+urlsplit(url).hostname
        if origin in self.robot_cache:return self.robot_cache[origin]
        try:
            result=self._request(origin+"/robots.txt")
        except FetchError as exc:
            if exc.status==404:self.robot_cache[origin]=None;return None
            raise FetchError("无法确认站点robots规则："+str(exc),exc.status)
        text=result.body.decode("utf-8","replace")
        if "<html" in text.lower() or not any(x in text.lower() for x in ("user-agent:","disallow:","allow:")):
            self.warnings.append("robots返回非规则内容，记录为未提供有效robots规则："+origin)
            parser=None
        else:
            parser=RobotFileParser();parser.parse(text.splitlines())
        self.robot_cache[origin]=parser
        return parser
    def fetch(self,url,conditional=None):
        for _ in range(4):
            url=canonical_url(url,self.hosts)
            parser=self._robots(url)
            if parser and not parser.can_fetch(USER_AGENT,url):raise FetchError("站点robots不允许采集此路径",403)
            result=self._request(url,conditional)
            # 海南栏目入口使用HTML meta导航而非HTTP跳转；限同一登记来源。
            soup=BeautifulSoup(result.body,"html.parser") if len(result.body)<8192 and result.status!=304 else None
            refresh=soup.find("meta",attrs={"http-equiv":lambda v:v and v.lower()=="refresh"}) if soup else None
            if not refresh:return result
            import re
            match=re.search(r"url\s*=\s*(.+)",refresh.get("content",""),re.I)
            if not match:raise FetchError("栏目导航缺少目标地址")
            base=result.url.replace("http://","https://",1)
            url=canonical_url(urljoin(base,match.group(1).strip(" '\"")),self.hosts)
            self.warnings.append("官方栏目HTML导航："+url);conditional=None
        raise FetchError("栏目HTML导航次数过多")

    def download(self,url,destination,conditional=None):
        """大文件流式写盘；仍执行同一白名单、robots、限速、重试与字节上限。"""
        url=canonical_url(url,self.hosts);rules=self._robots(url)
        if rules and not rules.can_fetch(USER_AGENT,url):raise FetchError('站点robots不允许下载此路径',403)
        Path(destination).parent.mkdir(parents=True,exist_ok=True)
        return self._request(url,conditional,destination)
