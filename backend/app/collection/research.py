"""开放科研样本独立存储，不关联任何本地教师身份。"""
import hashlib
import io
import json
import re
import pandas as pd
import numpy as np
from bs4 import BeautifulSoup
from urllib.parse import urljoin,unquote
from pathlib import Path
from flask import current_app
from backend.config import ROOT
from .parsers import ParseError

ZENODO_ID='21076929'
def research_parts(response,client,heartbeat=None):
    # 仓库robots禁止/api索引，使用其允许访问的公开记录页与页面上的下载链接。
    soup=BeautifulSoup(response.body,'html.parser');node=soup.select_one('[data-record]')
    if not node:raise ParseError('公开记录页未提供结构化元数据')
    data=json.loads(node['data-record']);meta=data['metadata']
    if str(data['id'])!=ZENODO_ID or not any(r.get('id')=='cc-by-4.0' for r in meta.get('rights',[])):
        raise ParseError('科研样本ID或开放许可不符，未导入')
    root=Path(current_app.config.get('PUBLIC_RAW_DIR',ROOT/'data'/'public_raw'))/'research';root.mkdir(parents=True,exist_ok=True)
    files=[];frames=[];source_rows=[]
    published_files=list(data.get('files',{}).get('entries',{}).values())
    links={unquote(a['href'].split('/files/',1)[1].split('?',1)[0]):urljoin('https://zenodo.org',a['href']) for a in soup.select('a[href]') if f'/records/{ZENODO_ID}/files/' in a['href']}
    for file in sorted(published_files,key=lambda x:x['key']):
        if not file['key'].endswith('.csv'):continue
        url=links.get(file['key'])
        if not url:raise ParseError('文件缺少允许的公开下载入口，不改用受限API')
        result=client.fetch(url);content=result.body
        expected=file['checksum']
        if not expected.startswith('md5:') or hashlib.md5(content).hexdigest()!=expected[4:]:raise ParseError('科研样本文件校验值不符')
        digest=hashlib.sha256(content).hexdigest();path=root/(digest+'.csv')
        if not path.exists():path.write_bytes(content)
        frame=pd.read_csv(io.BytesIO(content),sep=None,engine='python',encoding='utf-8-sig')
        frame.columns=[str(c).strip() for c in frame.columns]
        cols=[c for c in frame.columns if re.fullmatch(r'P\d+',c)]
        if len(cols)<5:raise ParseError('未识别到科研条目列，不导入未知结构')
        numeric=frame[cols].apply(pd.to_numeric,errors='coerce')
        valid=numeric.notna().all(axis=1)&numeric.apply(lambda s:s.between(1,5)&(s%1==0)).all(axis=1)
        clean=numeric.loc[valid].astype(int).reset_index(drop=True)
        source_rows.append([int(index)+2 for index in numeric.index[valid]])
        files.append({'name':file['key'],'url':url,'path':path.relative_to(root.parent).as_posix(),'sha256':digest,
            'publisher_checksum':expected,'input_rows':len(frame),'accepted_rows':len(clean),'excluded_rows':int((~valid).sum()),
            'excluded_columns':[c for c in frame.columns if c not in cols]})
        frames.append(clean)
        if heartbeat:heartbeat()
    if not frames or len(frames[0])<30:raise ParseError('科研文件未取得足够有效样本')
    frame=frames[0]
    same=all(f.equals(frame) for f in frames[1:])
    # 文件是同一问卷数据的不同整理，不按文件数叠加受访者。
    summary={'items':[{'key':c,'n':int(frame[c].count()),'mean':round(float(frame[c].mean()),4),
        'std':round(float(frame[c].std(ddof=1)),4),'distribution':{str(i):int((frame[c]==i).sum()) for i in range(1,6)}} for c in frame],
        'source_files_same_items':same,'item_count':len(frame.columns),'item_codes':frame.columns.tolist(),
        'range_check':'公开说明未明确量表端点；本次以1—5整数作为演示质检假设，对超界回答隔离待确认，不认定原回答错误。原件完整保留；排除汇总行与原编号；缺少P2不补造题目。',
        'interpretation':'条目含义及五构念对应未在公开文件中充分说明，只展示原题号描述统计，不强制换算本平台四维得分。',
        'sample_handling':'多个文件不重复计样；采用首个原始文件中符合演示质检规则的完整响应。每条记录保留CSV原始行号，原题语义与量表端点仍待作者确认。'}
    creators='; '.join(c.get('person_or_org',{}).get('name','') for c in meta.get('creators',[]))
    doi=data.get('pids',{}).get('doi',{}).get('identifier','')
    attribution=creators+' (2026). '+meta['title']+'. '+doi+'. CC BY 4.0.'
    parsed={'research':{'name':meta['title'][:300],'population':'印度尼西亚小学教师；横截面开放科研样本，不是海南教师样本',
        'licence':'CC BY 4.0','licence_url':'https://creativecommons.org/licenses/by/4.0/',
        'attribution':attribution[:700],'sample_count':len(frame),'expected_count':None,
        'description':'开放许可问卷数据，用于独立描述分析；未采集本校使用日志、培训完成或复测记录。',
        'files':files,'summary':summary},'records':frame.to_dict(orient='records'),'record_rows':source_rows[0],
        'issues':[{'field':'scale','reason':'量表端点未在仓库说明中明确；1—5为本平台质检假设，超界记录隔离待确认，不擅自改值。'}]}
    parts={'title':meta['title'][:500],'text':json.dumps({'metadata':meta,'files':files,'summary':summary},ensure_ascii=False,sort_keys=True),
        'publication_date':str(meta.get('publication_date',''))[:10] or None,'document_date':None,'issues':[],
        'metadata':{'html_meta':{},'attachments':[],'extraction_scope':'开放科研仓库JSON/CSV，校验出版方MD5并另存SHA256',
            'data_origin':'open_research','files':files,'licence':'CC BY 4.0','doi':doi}}
    return parts,parsed
