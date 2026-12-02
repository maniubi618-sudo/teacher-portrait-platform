"""海南年鉴教育表适配；省级精确值与公报原值独立保存。"""
import hashlib
import re
from decimal import Decimal
import json
from pathlib import Path
from backend.config import ROOT
from .parsers import STAGES,ParseError
from .pdf_support import read_pdf

CITIES=['海口市','三亚市','儋州市','五指山市','琼海市','文昌市','万宁市','东方市','定安县','屯昌县','澄迈县','临高县','白沙县','昌江县','乐东县','陵水县','保亭县','琼中县','三沙市']
def area_id(name):return 'HN'+hashlib.sha1(name.encode()).hexdigest()[:8]
def table_text(page):
    tokens=page.get('tokens',[])
    if not tokens or not all('box' in t for t in tokens):return page['text']
    groups=[]
    for token in sorted(tokens,key=lambda t:sum(p[1] for p in t['box'])/4):
        y=sum(p[1] for p in token['box'])/4
        group=next((g for g in groups if abs(g['y']-y)<9),None)
        if group is None:group={'y':y,'tokens':[]};groups.append(group)
        group['tokens'].append(token)
    return '\n'.join(' '.join(t['text'] for t in sorted(g['tokens'],key=lambda t:min(p[0] for p in t['box']))) for g in groups)
def parse_yearbook_pages(pages,title,reviews=None):
    rows=[];areas={};found_tables=set();issues=[]
    table_stages={'21-6':'senior','21-7':'junior','21-8':'primary'}
    for page in pages:
        text=table_text(page);flat=re.sub(r'[\u3000 \t]+',' ',text)
        # 目录页带点引导线，不能据此把其它章节数字误当数据。
        table=re.search(r'21\s*[-－—]\s*([678])\s*各市县[^\n]*[（(](20\d{2})年[）)]',flat)
        if table and '···' not in table.group():
            stage=table_stages['21-'+table.group(1)];year=int(table.group(2))
            if year<2023:continue
            matches=[]
            for line in text.splitlines():
                clean=re.sub(r'\s+','',line)
                region='460000' if re.match(r'全省(?:总计|合计)',clean) else None
                name=next((n for n in CITIES if clean.startswith(n)),None)
                if name:region=area_id(name)
                if not region:continue
                numbers=re.findall(r'(?<![A-Za-z])\b\d+\b',line)
                review=next((c for c in reviews or [] if c['page']==page['page'] and c['region']==name and c['metric']=='schools'),None)
                if review and len(numbers)==4:numbers.insert(0,str(review['value']))
                elif review and len(numbers)==5:numbers[0]=str(review['value'])
                # 单行依次为学校、毕业、招生、在校、专任教师，恰好5列才接受。
                if len(numbers)!=5:
                    issues.append({'field':'table','reason':f'PDF第{page["page"]}页地区行列数非5，未入库：'+line[:120]});continue
                values=list(map(int,numbers))
                if any(v<0 or v>20000000 for v in values):raise ParseError('年鉴数值超出范围')
                if name:areas[region]=name
                for metric,index,unit in [('schools',0,'所'),('students',3,'人'),('teachers',4,'人')]:
                    matches.append({'region_code':region,'stat_year':year,'education_stage':stage,'metric':metric,
                        'raw_value':str(values[index]),'raw_unit':unit,'value':Decimal(values[index]),'unit':unit,
                        'evidence':f'PDF第{page["page"]}页，表21-{table.group(1)}；原行：{line.strip()}',
                        'note':('学校数OCR小字号经原图校对；' if review and metric=='schools' else '')+'年鉴原表按市县列示；三沙可能未单列，省合计不作强制加总校验；与公报精度分别保留。'})
            if len({r['region_code'] for r in matches})<10:raise ParseError('年鉴市县表有效行不足10，停止发布待核验')
            rows.extend(matches);found_tables.add((year,stage))
        if re.search(r'21\s*[-－—]\s*11\s*历年各级普通学校生师比',flat) and '···' not in flat[flat.find('21-11'):flat.find('21-11')+70]:
            for match in re.finditer(r'(?m)^\s*(20\d{2})\s+(\d+\.\d+)\s+(\d+\.\d+)\s+(\d+(?:\.\d+)?)\s+',text):
                year=int(match.group(1))
                if year<2023:continue
                for index,stage in enumerate(['primary','junior','senior'],2):
                    value=match.group(index)
                    rows.append({'region_code':'460000','stat_year':year,'education_stage':stage,'metric':'student_teacher_ratio',
                        'raw_value':value,'raw_unit':'X:1','value':Decimal(value),'unit':'学生/教师',
                        'evidence':f'PDF第{page["page"]}页，表21-11；原行：'+match.group().strip(),
                        'note':'直接引用年鉴明示生师比；表注未计算代课教师和兼任教师，不由四舍五入公报人数推算。'})
    if not rows:raise ParseError('未提取到已适配的年鉴教育表，禁止用其它章节数值替代')
    keys=[(r['region_code'],r['stat_year'],r['education_stage'],r['metric']) for r in rows]
    if len(keys)!=len(set(keys)):raise ParseError('年鉴表存在重复统计键，待核查')
    return {'regional_statistics':rows,'areas':areas,'issues':issues,'tables':sorted(found_tables)}

def yearbook_parts(path,url,heartbeat=None):
    # 首轮原文已核验的页位；仍逐页检查表号和统计年度，不依靠页位认定内容。
    # 后续年鉴若改版，只会返回未识别，需更新适配。
    bookyear=2024 if '/2024/' in url else 2025 if '/2025/' in url else None
    if not bookyear:raise ParseError('尚未登记此年鉴版本的页码适配')
    selected=[398,399,400,402] if bookyear==2024 else [444,445,446,449]
    data=read_pdf(path,page_numbers=selected,heartbeat=heartbeat,ocr=True,need_boxes=True)
    review_path=ROOT/'data'/'reviews'/f'hainan-yearbook-{bookyear}.json'
    review=json.loads(review_path.read_text(encoding='utf-8')) if review_path.exists() else None
    accepted=review and review['sha256']==data['sha256']
    parsed=parse_yearbook_pages(data['pages'],f'海南统计年鉴{bookyear}',review['cells'] if accepted else None)
    parts={'title':f'海南统计年鉴{bookyear} · 教育统计表','text':'\n'.join(p['text'] for p in data['pages']),
        'publication_date':None,'document_date':None,'issues':parsed['issues'],
        'metadata':{'html_meta':{},'attachments':[],'extraction_scope':'官方年鉴PDF教育表','pdf_sha256':data['sha256'],
            'pdf_page_count':data['page_count'],'pages':[p['page'] for p in data['pages']],'book_year':bookyear,
            'review':{'path':str(review_path.relative_to(ROOT)),'method':review['method'],'cells':len(review['cells'])} if accepted else None,
            'note':'年鉴年份不是统计年度；统计年份按每张表标题或历史行读取。'}}
    return parts,parsed
