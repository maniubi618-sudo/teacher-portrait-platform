from types import SimpleNamespace
from decimal import Decimal
import pytest
from backend.app.collection.parsers import document_parts,statistics,resources,discover,ParseError
from backend.app.collection.http import canonical_url,FetchError

def page(title,text,meta=""):
    return ('<html><head><meta name="ArticleTitle" content="'+title+'">'+meta+'</head><body><div class="TRS_Editor">'+text+'</div></body></html>').encode()

def test_statistical_sections_units_and_private_school_not_overwrite():
    body=page("2025年全国教育事业发展统计公报","""<p>（一）小学</p><p>全国共有普通小学12.83万所，在校生1.08亿人，专任教师659.1万人，生师比15.44:1。</p>
        <p>（二）初中</p><p>全国共有初中5.2万所，在校生5509.34万人，专任教师410.66万人。</p>
        <p>（一）普通高中</p><p>全国共有普通高中1.61万所，在校生3039.50万人，专任教师237.20万人。</p>
        <p>七、民办教育</p><p>普通小学2000所，专任教师10000人。</p>""")
    result=statistics(document_parts(body))
    def field(stage,metric):return next(x for x in result["statistics"] if x["education_stage"]==stage and x["metric"]==metric)
    assert field("primary","students")["value"]==Decimal("108000000")
    assert field("primary","schools")["value"]==Decimal("128300")
    assert field("junior","teachers")["value"]==Decimal("4106600")
    assert field("senior","teachers")["value"]==Decimal("2372000")
    assert field("junior","student_teacher_ratio")["value"] is None

def test_hainan_digit_whitespace_doctoral_and_missing():
    body=page("2024年海南省国民经济和社会发展统计公报","""<p>普通高等学校26所，博士学位教师数4183人，在校学生31.81万人。</p>
        <p>普通高中14\n9所，专任教师1.75万人，在校学生22.83万人。普通初中39 2所，专任教师3.\n26万人，在校学生43.33万人。</p>
        <p>中等职业学校57所。普通小学12 36所，专任教师5.71万人，在校学生85.39万人。</p>""")
    data=statistics(document_parts(body))["statistics"]
    assert len(data)==12
    assert next(x for x in data if x["education_stage"]=="junior" and x["metric"]=="schools")["value"]==392
    assert all(x["value"]!=4183 for x in data if x["value"] is not None)
    assert all(x["value"] is None for x in data if x["metric"]=="student_teacher_ratio")

def test_dates_resource_semantics_and_attachments():
    body=page("关于举办杭州市余杭区人工智能研修班的通知","""<p>发布日期：2026-10-20</p><p>培训对象：杭州市余杭区教师</p>
        <p>人工智能、数字素养、课堂应用。共12学时。报名截止：2026年10月25日。</p><a href="x.pdf">附件</a>""",
        '<meta name="PubDate" content="2026-10-19">')
    parts=document_parts(body)
    assert parts["publication_date"]=="2026-10-20" and parts["issues"]
    result=resources(parts,"training","CN")
    assert result["applicable_region"]=="other" and result["hours"]==12
    assert parts["metadata"]["attachments"][0]["url"]=="x.pdf"
    report=document_parts(page("海南省人工智能教师培训圆满结业","<p>海南省中小学教师数字素养培训圆满结业，回顾培训活动与实践，内容为公开报道，不是报名入口。本段是离线测试样例，用于验证历史培训分类，不对应实际培训名额。</p>"))
    assert resources(report,"training","CN")["resource_type"]=="training_report"

def test_url_business_parameters_and_discovery():
    a=canonical_url("https://teta.ncet.edu.cn/show.do?id=one&utm_source=x#top",["teta.ncet.edu.cn"])
    b=canonical_url("https://teta.ncet.edu.cn/show.do?id=two",["teta.ncet.edu.cn"])
    assert a!=b and "id=one" in a and "utm_" not in a
    for url in ["http://teta.ncet.edu.cn/x","https://127.0.0.1/x","https://teta.ncet.edu.cn.evil.org/x","https://user@teta.ncet.edu.cn/x"]:
        with pytest.raises(FetchError):canonical_url(url,["teta.ncet.edu.cn"])
    source=SimpleNamespace(kind="training",hosts=["teta.ncet.edu.cn"])
    urls=discover(b'<a href="show.do?id=one">AI teacher training</a><a href="show.do?id=two">AI classes</a>',"https://teta.ncet.edu.cn/list",source)
    assert len(urls)==2

def test_unrecognized_page_does_not_output_statistics():
    with pytest.raises(ParseError):statistics(document_parts(page("网站首页","<p>欢迎访问公开网站，本页不包含任何教育学段统计。页面导航和公告信息仅供访问，不代表真实统计数据。</p>")))

def test_moe_redesigned_policy_body_keeps_header_provenance():
    body=('<html><head><title>教育部数字化教师发展行动通知</title></head><body><div>网站导航、登录和服务</div><p>生成日期：2025-07-03</p><p>发文机构：教育部办公厅</p><div id="downloadContent"><p>为深入贯彻教育数字化发展要求，现组织实施教师数字素养提升和人工智能教学实践。本段为离线解析样例，用于核验正文提取不混入导航。</p></div></body></html>').encode()
    parts=document_parts(body)
    assert '网站导航' not in parts['text'] and parts['document_date']=='2025-07-03'
    assert resources(parts,'policy','CN')['publisher']=='教育部办公厅'
