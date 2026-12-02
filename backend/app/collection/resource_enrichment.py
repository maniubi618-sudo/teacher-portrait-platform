import hashlib
import json
import re
from datetime import date
from pathlib import Path
from flask import current_app
from backend.config import ROOT
from .http import PublicHttpClient
from .pdf_support import read_pdf
from .parsers import date_text

def learning_parts(body):
    # 课程目录的时长和带数字的标题分别读取DOM，避免通用数字清洗将两者拼接。
    from bs4 import BeautifulSoup,UnicodeDammit
    from .parsers import document_parts
    parts=document_parts(body)
    soup=BeautifulSoup(UnicodeDammit(body).unicode_markup or '', 'html.parser')
    if soup.title:parts['title']=soup.title.get_text(' ',strip=True)[:500]
    units=[]
    for node in soup.select('.video-title'):
        name=node.select_one('.title');duration=node.select_one('.time');chapter=node.find_parent(class_='chapter')
        heading=chapter.select_one('.chapter-title .title') if chapter else None
        match=re.fullmatch(r'(\d{1,2}):(\d{2}):(\d{2})',duration.get_text(strip=True) if duration else '')
        if name and match:
            units.append({'title':name.get_text(' ',strip=True),'chapter':heading.get_text(' ',strip=True) if heading else '',
                'seconds':int(match[1])*3600+int(match[2])*60+int(match[3]),'display_duration':match.group()})
    parts['metadata']['learning_units']=units
    return parts

def enrich_attachments(parts,heartbeat=None,client=None):
    """只读取已登记官方附件，不进入第三方PDF查看器或报名系统。"""
    own_client=client is None
    client=client or PublicHttpClient(['res.teta.ncet.edu.cn'],heartbeat=heartbeat,max_bytes=50*1024*1024)
    root=Path(current_app.config.get('PUBLIC_RAW_DIR',ROOT/'data'/'public_raw'))
    pages=[];artifacts=[]
    try:
        for link in parts['metadata'].get('attachments',[]):
            url=link['url'].replace('http://','https://',1)
            if not url.startswith('https://res.teta.ncet.edu.cn/') or not url.lower().endswith('.pdf'):continue
            response=client.fetch(url)
            if not response.body.startswith(b'%PDF-'):raise ValueError('附件响应不是PDF')
            digest=hashlib.sha256(response.body).hexdigest()
            relative=Path('ncet_attachments')/(digest+'.pdf');path=root/relative
            path.parent.mkdir(parents=True,exist_ok=True)
            if not path.exists():path.write_bytes(response.body)
            extraction=read_pdf(path,cache_dir=root/'pdf_text',heartbeat=(lambda *_:heartbeat()) if heartbeat else None)
            for page in extraction['pages']:page['url']=url;pages.append(page)
            artifacts.append({'url':url,'sha256':digest,'raw_path':relative.as_posix(),
                'page_count':extraction['page_count'],'state':'parsed' if all(p['method']!='pending_ocr' for p in extraction['pages']) else 'pending_ocr'})
            link.update(state=artifacts[-1]['state'],sha256=digest,page_count=extraction['page_count'])
            if link['state']=='parsed':link['title']='官方公告PDF原文（已提取）'
    finally:
        if own_client:client.close()
    if pages:
        parts['text']=parts['text']+'\n\n'+'\n'.join(f'[PDF第{p["page"]}页]\n'+p['text'] for p in pages)
        parts['metadata'].update(pdf_artifacts=artifacts,attachment_checksums=[a['sha256'] for a in artifacts],
            extraction_scope='官方目录 + PDF文本/OCR（逐页证据）')
        parts['issues']=[i for i in parts['issues'] if i.get('field')!='attachment']
        if any(p['method']=='pending_ocr' for p in pages):
            parts['issues'].append({'field':'attachment','reason':'部分扫描页待OCR；可安装requirements-ocr.txt后重试，未识别字段保留缺失'})
    return pages

def training_fields(parts,parsed,pages):
    if not pages:return parsed
    evidence={};full='\n'.join(p['text'] for p in pages)
    def record(key,page,quote,value):
        evidence.setdefault(key,[]).append({'page':page['page'],'quote':quote[:800],'value':value,
            'method':page['method'],'confidence':page['confidence'],'url':page.get('url')})
    # 身份由原文标题和PDF明示机构共同验证，不从门户域名推定。
    for page in pages[:3]:
        issuer='教育部教育技术与资源发展中心（中央电化教育馆）' if parts['title'].startswith('教育部教育技术与资源发展中心') else '中央电化教育馆培训中心'
        if issuer in re.sub(r'\s+','',page['text']):
            parsed['publisher']=issuer;record('publisher',page,issuer,issuer);break
    for page in pages:
        text=page['text']
        match=re.search(r'(?:[一二三四五六七八九十]+、\s*)?(?:培训对象|参加对象|参训对象)\s*\n([\s\S]+?)(?=\n[一二三四五六七八九十]+、|$)',text)
        if match:
            value=re.sub(r'\s+','',match.group(1)).strip()[:500]
            if len(value)>5:
                parsed['audience']=value;record('audience',page,match.group(),value);break
    # 仅明示总学时入数值字段；每次学时、视频时长和课时不能冒充认定总学时。
    totals=[]
    for page in pages:
        for match in re.finditer(r'(?:总计|共计|共)\s*(\d+(?:\.\d+)?)\s*学时',page['text']):
            if page['confidence']<.9:continue
            totals.append(float(match.group(1)));record('hours',page,match.group(),float(match.group(1)))
    parsed['hours']=totals[0] if len(set(totals))==1 else None
    options=[]
    for page in pages:
        for match in re.finditer(r'(\d+)\s*课时',page['text']):
            if match.group(1) in ('30','50'):
                option={'value':int(match.group(1)),'unit':'课时'}
                if option not in options:options.append(option);record('duration_options',page,match.group(),option)
    fee_quotes=[]
    for page in pages:
        text=re.sub(r'\n','',page['text'])
        for pattern in [r'(?:培训费用标准为|培训费用为|培训收费|线下培训收费)\s*(\d+(?:\.\d+)?元/人(?:/班|/课时)?)',
                        r'每人缴费总计为(\d+(?:\.\d+)?元)']:
            for match in re.finditer(pattern,text):
                if page['confidence']<.9:continue
                value=match.group(1)
                if value not in fee_quotes:fee_quotes.append(value);record('fee',page,match.group(),value)
    parsed['fee']='；'.join(fee_quotes)[:100] if fee_quotes else None
    if '线上培训收费详见报名页面' in re.sub(r'\s+','',full) and parsed['fee']:
        parsed['fee']=(parsed['fee']+'；线上费用详见报名页面')[:100]
    # PDF落款只能作为成文日期，绝不当作网页发布日期。
    dates=[]
    for page in pages:
        for match in re.finditer(r'(?m)^\s*(20\d{2}年\s*\d{1,2}月\s*\d{1,2}日)\s*$',page['text']):
            value=date_text(match.group(1))
            if value and page['confidence']>=.9:dates.append(value);record('document_date',page,match.group(),value)
    if len(set(dates))==1:parts['document_date']=dates[0]
    activity_end=None
    if '系列' not in parts['title']:
        for page in pages[:3]:
            match=re.search(r'(?:培训时间|时间)\s*[：:]\s*(20\d{2})年(\d{1,2})月(\d{1,2})\s*[-—至]\s*(\d{1,2})日',re.sub(r'\s+','',page['text']))
            if match:
                try:activity_end=date(int(match.group(1)),int(match.group(2)),int(match.group(4))).isoformat()
                except ValueError:continue
                record('activity_end',page,match.group(),activity_end);break
    if activity_end and activity_end<date.today().isoformat():parsed['validity']='event_ended'
    if '课程周期：8周' in re.sub(r'\s+','',full) and '课程周期：4周' in re.sub(r'\s+','',full):
        parts['issues'].append({'field':'schedule','reason':'通知与附件分别出现8周及4周安排，存在冲突，须以发布平台确认'})
    for key in ['audience','hours','fee']:
        if parsed.get(key) is None:parts['issues'].append({'field':key,'reason':'PDF未取得可无歧义提取的完整值，保留缺失'})
    if not parts['publication_date']:parts['issues'].append({'field':'publication_date','reason':'PDF成文日期与网页发布日期分别记录；目录未提供完整发布日期'})
    parts['metadata'].update(field_evidence=evidence,duration_options=options,activity_end=activity_end)
    parsed['summary']=re.sub(r'\s+',' ',full)[:500]
    return parsed

def enrich_learning(parts,parsed):
    text=parts['text'];lines=[line.strip() for line in text.splitlines() if line.strip()]
    chapter='';units=[]
    for index,line in enumerate(lines):
        if re.match(r'第[一二三四五六七八九十\d]+[章节]',line):chapter=line
        match=re.fullmatch(r'(\d{1,2}):(\d{2}):(\d{2})',line)
        if match and index:
            seconds=int(match[1])*3600+int(match[2])*60+int(match[3])
            units.append({'title':lines[index-1],'chapter':chapter,'seconds':seconds,'display_duration':line})
    parsed.update(resource_type='learning_resource',hours=None,audience='教师及教育工作者；平台面向职教，含跨学段案例，具体适配需核对',
        education_stages=['primary','junior','senior','higher'],
        eligibility_note='官方公开课程目录，仅作自主学习参考；观看可能需要登录，视频时长不是认定培训学时，不生成个人完成记录。')
    if '长期有效' in text:parsed['validity']='ongoing'
    # 课程介绍优先，排除网页讲师/导航等无关内容。
    match=re.search(r'课程详情\s*\n[\s\S]*?(聚焦[\s\S]+?)(?:课程资料|讲师介绍|$)',text)
    if match:parsed['summary']=re.sub(r'\s+',' ',match.group(1))[:500]
    units=parts['metadata'].get('learning_units') or units
    parts['metadata'].update(learning_units=units,video_seconds=sum(u['seconds'] for u in units),extraction_scope='官方课程目录/介绍；不下载视频、不代登录')
    return parsed
