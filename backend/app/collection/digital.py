"""数字化汇总指标保持原时间窗、限定词和单位，不制造覆盖率。"""
import re
from decimal import Decimal
from .parsers import ParseError

def parse_digital(parts,region):
    text=re.sub(r'\s+','',parts['text']);rows=[]
    year=int(parts['publication_date'][:4]) if parts['publication_date'] else None
    rules=[
      ('summer_teacher_learners','暑期研修上线教师',r'2023年暑期[^。]{0,180}?(近)(\d+(?:\.\d+)?)万名教师上线学习','人','2023年暑期',10000),
      ('summer_clicks','暑期教师研修点击量',r'研修点击量累计(超过)(\d+(?:\.\d+)?)亿次','次','2023年暑期累计',100000000),
      ('teacher_reach','国家平台辐射教师',r'辐射()(\d+(?:\.\d+)?)万名教师','人','截至原文发布时的平台辐射范围',10000),
      ('learning_resources','中小学资源条目',r'中小学资源()(\d+(?:\.\d+)?)万条','条','截至原文发布时累计',10000),
      ('teacher_training_total','寒暑假教师研修累计参训',r'累计参训教师(达)(\d+(?:\.\d+)?)万人次','人次','自2022年以来至原文发布时累计',10000),
    ]
    for key,name,pattern,unit,period,factor in rules:
        match=re.search(pattern,text)
        if not match:continue
        rows.append({'region_code':region,'key':key,'name':name,'year':2023 if key.startswith('summer_') else year,
            'period':period,'value':Decimal(match.group(2))*factor,'unit':unit,'qualifier':match.group(1) or '原文值',
            'evidence':text[max(0,match.start()-45):match.end()+100],
            'note':'保留原文限定词与统计时间窗；累计人次不等于去重人数，不计算覆盖率，不推算市县或个人得分。'})
    extras=[
        ('registered_users','国家平台累计注册用户',r'国家智慧教育公共服务平台累计注册用户(超)(\d+(?:\.\d+)?)亿','人','截至原文发布时累计',100000000,region,year),
        ('platform_views','国家平台累计浏览量',r'浏览量(突破)(\d+(?:\.\d+)?)亿','次','截至原文发布时累计',100000000,region,year),
        ('hainan_visits_relative_2022','海南国家平台访问人次相对2022年',r'截至2024年11月，在海南，全省2024年国家中小学智慧教育平台的访问人次为2022年的()(\d+(?:\.\d+)?)倍多','倍','2024年截至11月，相对2022年',1,'460000',2024),
    ]
    for key,name,pattern,unit,period,factor,target,target_year in extras:
        match=re.search(pattern,text)
        if match:rows.append({'region_code':target,'key':key,'name':name,'year':target_year,'period':period,
            'value':Decimal(match.group(2))*factor,'unit':unit,'qualifier':match.group(1) or '超过',
            'evidence':text[max(0,match.start()-25):match.end()+80],
            'note':'原文公开报道；倍数仅保留原文比较，未取得绝对访问量及分母，不能推算覆盖率或归因个人能力。'})
    if not rows:raise ParseError('未匹配登记数字化指标，不从一般教育规模或政策目标推造数字')
    return {'indicators':rows,'issues':parts['issues']}
