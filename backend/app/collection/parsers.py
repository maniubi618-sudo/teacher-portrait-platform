"""针对已登记官方HTML的确定性解析；不调用语言模型推断统计或课程效果。"""
import re
from datetime import date
from decimal import Decimal
from urllib.parse import urljoin
from bs4 import BeautifulSoup, UnicodeDammit
from .http import canonical_url, FetchError

STAGES={"primary":"小学","junior":"初中","senior":"普通高中"}
METRICS={"schools":"学校数","teachers":"专任教师数","students":"在校生数","student_teacher_ratio":"生师比"}
TOPIC_WORDS=["数字素养","数字化","人工智能","AI","生成式","智慧教育","智能体"]
PATTERN=re.compile(r"普通小学|小学阶段|(?<!中)小学(?=\s*(?:[\n\[\]［］。；]|$))|普通初中|初中阶段|初级中学|初中(?=\s*(?:[\n\[\]［］。；]|$))|普通高中|中等职业|高等教育|普通高等学校|特殊教育")
NUMBER=r"([0-9][0-9,，]*(?:\.[0-9]+)?)"
class ParseError(Exception):pass

def date_text(value):
    if not value:return None
    match=re.search(r"(20\d{2})\s*[-年/.]\s*(\d{1,2})\s*[-月/.]\s*(\d{1,2})",str(value))
    if not match:return None
    try:return date(*map(int,match.groups())).isoformat()
    except ValueError:return None

def document_parts(body):
    soup=BeautifulSoup(UnicodeDammit(body).unicode_markup or "","html.parser")
    metas={str(m.get("name") or m.get("property") or "").lower():m.get("content","") for m in soup.find_all("meta")}
    title=metas.get("articletitle") or metas.get("og:title")
    if not title:
        html_title=soup.title.get_text(" ",strip=True) if soup.title else ""
        headings=[x.get_text(" ",strip=True) for x in soup.select("h1,h2,.article-title,.title")]
        meaningful=[x for x in headings if len(x)>8 and ">" not in x and "首页" not in x]
        title=html_title if any(w in html_title for w in ["公报","通知","标准","行动"]) else max(meaningful,key=len,default=html_title)
    title=title.strip()
    # 附件只保存链接；不声称解析了PDF正文。
    attachments=[{"title":a.get_text(" ",strip=True)[:150],"url":a.get("href")} for a in soup.find_all("a",href=True) if re.search(r"\.(pdf|docx?|xlsx?)(?:\?|$)",a["href"],re.I)]
    for frame in soup.find_all("iframe",src=True):
        from urllib.parse import urlsplit,parse_qs
        params=parse_qs(urlsplit(frame["src"]).query)
        for target in params.get("furl",[]):
            if target.startswith(("https://res.teta.ncet.edu.cn/","http://res.teta.ncet.edu.cn/")):
                attachments.append({"title":"公告PDF附件（待提取）","url":target})
    for node in soup.select("script,style,nav,header,footer,noscript,sup"):node.decompose()
    candidate=None
    page_text=soup.get_text("\n",strip=True)
    for selector in ["#downloadContent",".TRS_Editor",".TRS_UEDITOR","#zoom",".article-content",".article_con",".articleContent","#content",".maincontent",".content"]:
        found=soup.select_one(selector)
        if found and len(found.get_text(strip=True))>=60:candidate=found;break
    content=candidate or soup.body or soup
    text=content.get_text("\n",strip=True)
    # 官方旧页面将同一个数字拆在多个span中；保留原始HTML供核验。
    text=re.sub(r"(?<=[\d.])[ \u00a0\u3000\n]+(?=\d)","",text)
    text=text.replace("\u200b","").replace("\r","")
    if (len(text)<60 and not attachments) or re.search(r"验证码|访问过于频繁|安全验证|疑似攻击|访问被拦截",title):
        raise ParseError("未取得可识别正文，可能为访问限制或页面改版")
    published=date_text(metas.get("pubdate") or metas.get("publishdate") or metas.get("article:published_time"))
    visible=re.search(r"(?:发布日期|发布时间|发布|时间)\s*[：:]\s*((?:20\d{2})[-年/.\s\d月日:]+)",page_text[:2000])
    visible_date=date_text(visible.group(1)) if visible else None
    issues=[]
    if len(text)<60 and attachments:
        issues.append({"field":"attachment","reason":"页面仅提供附件，HTML正文不足；附件待提取"})
    if published and visible_date and published!=visible_date:
        issues.append({"field":"publication_date","reason":"元数据与正文发布日期不一致，保留两者待核验"})
    doc_date_match=re.search(r"(?:成文日期|生成日期)\s*[：:]?\s*((?:20\d{2})[-年/.\s\d月日:]+)",page_text)
    publisher_match=re.search(r"发文机构\s*[：:]\s*([^\n]{2,100})",page_text)
    doc_date=date_text(doc_date_match.group(1)) if doc_date_match else None
    return {"title":title[:500],"text":text,"publication_date":visible_date or published,"document_date":doc_date,
        "metadata":{"html_meta":metas,"metadata_publication_date":published,"visible_publication_date":visible_date,"attachments":attachments,
            "visible_publisher":publisher_match.group(1).strip() if publisher_match else None},
        "issues":issues}

def stage_key(word):
    if "小学" in word:return "primary"
    if "初中" in word or "初级中学" in word:return "junior"
    if "普通高中" in word:return "senior"
    return None

def statistics(parts):
    title,text=parts["title"],parts["text"]
    year_match=re.search(r"(20\d{2})年.*(?:统计公报|教育事业)",title)
    if not year_match:raise ParseError("标题未明确统计年度或不是统计公报")
    year=int(year_match.group(1))
    if year<2023 or year>date.today().year:raise ParseError("统计年度不在本期采集范围")
    anchors=list(PATTERN.finditer(text));found={};issues=list(parts["issues"])
    patterns={
        "schools":(r"(?:学校|小学|初中|高中)(?:数)?\s*(?:共?有|为)?\s*"+NUMBER+r"\s*([万亿]?所)","所"),
        "teachers":(r"专任教师(?:数)?\s*(?:共?有|为)?\s*"+NUMBER+r"\s*([万亿]?人)","人"),
        "students":(r"在校(?:学)?生(?:数)?\s*(?:共?有|为)?\s*"+NUMBER+r"\s*([万亿]?人)","人"),
        "student_teacher_ratio":(r"生师比\s*(?:为)?\s*"+NUMBER+r"\s*[：:]\s*1","学生/教师")
    }
    for position,anchor in enumerate(anchors):
        stage=stage_key(anchor.group())
        if not stage or stage in found:continue
        end=len(text)
        for other in anchors[position+1:]:
            if stage_key(other.group())!=stage:
                end=other.start();break
        segment=text[anchor.start():min(end,anchor.start()+14000)]
        values=[]
        for metric,(pattern,unit) in patterns.items():
            match=re.search(pattern,segment)
            if match:
                raw=match.group(1);raw_unit=match.group(2) if metric!="student_teacher_ratio" else "X:1"
                factor=100000000 if raw_unit.startswith("亿") else 10000 if raw_unit.startswith("万") else 1
                value=Decimal(raw.replace(",","").replace("，",""))*factor
                if value<0 or value>Decimal("10000000000"):raise ParseError("统计值超出合理数量范围")
                values.append({"stat_year":year,"education_stage":stage,"metric":metric,"raw_value":raw,"raw_unit":raw_unit,
                    "value":value,"unit":unit,"evidence":segment[max(0,match.start()-30):match.end()+35][:250],
                    "note":"原文以"+raw_unit[0]+"为单位，换算不增加原始统计精度" if factor!=1 else "原文直接提取"})
            else:
                values.append({"stat_year":year,"education_stage":stage,"metric":metric,"raw_value":None,"raw_unit":None,
                    "value":None,"unit":unit,"evidence":None,"note":"原文未明确提供，保留缺失"})
        if not any(v["value"] is not None for v in values):continue
        # 原文仅一个指标时也保留，但不会把缺失项填成零。
        found[stage]=values
    if not found:raise ParseError("没有识别到可定位的学段统计，未发布任何数字")
    for stage,values in found.items():
        for item in values:
            if item["value"] is None:issues.append({"field":stage+"."+item["metric"],"reason":item["note"]})
    return {"statistics":[row for values in found.values() for row in values],"issues":issues,"stat_year":year}

def resources(parts,kind,source_region):
    title,text=parts["title"],parts["text"]
    if kind=="policy":rtype="policy"
    elif any(word in title for word in ["结业","圆满","收官","纪实","动态"]):rtype="training_report"
    elif "通知" in title or "培训班" in title or "研修班" in title:rtype="training_notice"
    else:rtype="learning_resource"
    terms=title+"\n"+text[:8000]
    topics=[word for word in TOPIC_WORDS if word.lower() in terms.lower()]
    if not topics:raise ParseError("未匹配教师数字化发展主题，不作为推荐参考")
    audience_match=re.search(r"(?:参加对象|培训对象|参训对象|适用对象|面向对象)\s*[：:、]?\s*([^\n]{3,300})",text)
    if not audience_match:
        audience_match=re.search(r"(?:参加对象|培训对象|参训对象)\s*\n\s*([^\n]{3,300})",text)
    audience=audience_match.group(1).strip() if audience_match else None
    if not audience:
        title_audience=re.search(r"(?:中小学|初中|小学|高中)[^，。\n]{0,24}?教师",title)
        if title_audience:
            audience=title_audience.group();parts["metadata"]["audience_evidence"]="标题："+audience
    # 发布机构级别不能代替适用范围；明确外地定向培训排除于海南个人推荐。
    region="460000" if "海南" in title or (audience and "海南" in audience) or source_region=="460000" else "CN"
    external=["杭州市","余杭区","北京市","上海市","深圳市","广州市","泉州市","福建省","浙江省","广东省","湖北省","河南省"]
    if rtype!="policy" and any(word in title or (audience and word in audience) for word in external):region="other"
    restricted=any(word in title or (audience and word in audience) for word in ["我校","本校","本区","专属"])
    if restricted:region="restricted"
    stages=[]
    for key,words in {"primary":["小学","中小学","基础教育"],"junior":["初中","中小学","基础教育"],"senior":["高中","中小学","基础教育"],"higher":["高校","职业院校","大学教师"]}.items():
        if any(word in terms for word in words):stages.append(key)
    if rtype=="policy" and not stages:stages=["primary","junior","senior","higher"]
    dimensions=[]
    for dimension,words in {0:["人工智能","AI","智能备课","智能批改","生成式"],1:["数字资源","课堂","工具","智慧教育"],2:["教学设计","教学评价","反思","数字素养"],3:["培训","研修","专业发展"]}.items():
        if any(w.lower() in terms.lower() for w in words):dimensions.append(dimension)
    expiry=re.search(r"(?:报名截止(?:时间)?|报名截至|报名时间截止|有效期至)\s*[：:]?\s*((?:20\d{2})[-年/.\s\d月日]+)",text)
    valid_until=date_text(expiry.group(1)) if expiry else None
    validity="expired" if valid_until and valid_until<date.today().isoformat() else "dated" if valid_until else "unknown"
    if rtype in ("policy","training_report"):validity="reference_only"
    hours_match=re.search(NUMBER+r"\s*学时",text)
    hours=float(hours_match.group(1).replace(",","")) if hours_match else None
    fee_match=re.search(r"(?:培训费|费用标准|收费标准)\s*[：:]\s*([^\n]{1,80})",text)
    eligible="仅作公开参考；报名资格、费用与有效期以原网站为准。"
    if region in ("other","restricted"):eligible="原文存在外地或单位定向条件，不作为本省教师可参加培训推荐。"
    if rtype=="policy":eligible="政策依据，不是课程，不产生个人培训完成记录。"
    if rtype=="training_report":eligible="历史培训报道，不是当前可报名课程。"
    return {"resource_type":rtype,"publisher":parts["metadata"].get("visible_publisher") or parts["metadata"]["html_meta"].get("contentsource"),
        "applicable_region":region,"audience":audience,"education_stages":stages,"topics":topics,"dimensions":dimensions,
        "hours":hours,"fee":fee_match.group(1) if fee_match else None,"valid_until":valid_until,"validity":validity,
        "summary":re.sub(r"\s+"," ",text)[:500],"eligibility_note":eligible}

def discover(body,url,source):
    soup=BeautifulSoup(UnicodeDammit(body).unicode_markup or "","html.parser");links=[]
    for anchor in soup.find_all("a",href=True):
        title=anchor.get_text(" ",strip=True)
        if source.kind=="statistics":
            match=re.search(r"(20\d{2})年.*(?:统计公报|教育事业)",title)
            if not match or not 2023<=int(match.group(1))<=date.today().year:continue
        elif not any(word.lower() in title.lower() for word in TOPIC_WORDS):continue
        try:target=canonical_url(urljoin(url,anchor["href"]),source.hosts)
        except (FetchError,ValueError):continue
        if target not in links:links.append(target)
    return links

def listing_hints(body,url,source):
    soup=BeautifulSoup(UnicodeDammit(body).unicode_markup or "","html.parser");hints={}
    for anchor in soup.find_all("a",href=True):
        title=anchor.get_text(" ",strip=True)
        if len(title)<10:continue
        card=anchor.find_parent("li") or anchor.parent
        summary=card.get_text(" ",strip=True)
        if not any(word.lower() in summary.lower() for word in TOPIC_WORDS):continue
        try:target=canonical_url(urljoin(url,anchor["href"]),source.hosts)
        except (FetchError,ValueError):continue
        if "showBulletin" not in target:continue
        hints[target]={"title":title[:500],"summary":summary[:1500],"listing_url":url}
    return hints

def discover_directories(body,url,source):
    """海南年度目录嵌在官方iframe中，只扩展同栏目且2023年以后的年度导航。"""
    if source.id!="hainan_statistics":return []
    soup=BeautifulSoup(body,"html.parser");targets=[x["src"] for x in soup.select("iframe[src]")]
    for anchor in soup.select("a[href]"):
        year=re.fullmatch(r"(20\d{2})年?",anchor.get_text(strip=True))
        if year and 2023<=int(year.group(1))<=date.today().year:targets.append(anchor["href"])
    urls=[]
    for target in targets:
        try:target=canonical_url(urljoin(url,target),source.hosts)
        except (FetchError,ValueError):continue
        if "/tjj/tjgb/" in target and (target.endswith("/") or target.endswith("gb_list.html")) and target not in urls:urls.append(target)
    return urls
