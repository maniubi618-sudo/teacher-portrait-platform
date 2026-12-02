"""Interpret the official launch report and the regional training notice."""
import re
from datetime import date

from .parsers import ParseError, date_text, resources
from bs4 import BeautifulSoup

TEACHER_CENTER_URL = "https://jiaoshi.smartedu.cn/"


def record_policy_date_conflict(parts):
    signature = re.search(r"国家数据局\s*(20\d{2}年\d{1,2}月\d{1,2}日)", parts["text"])
    signed = date_text(signature[1]) if signature else None
    recorded = parts["document_date"]
    if signed and recorded and signed != recorded:
        parts["issues"].append({"field": "document_date",
                                "reason": f"文档目录日期{recorded}，正文落款{signed}，分别保留"})
        parts["metadata"]["signature_date"] = signed


def reviewed_resource(parts, source_id, response):
    text = re.sub(r"\s+", "", parts["text"])
    if source_id == "smartedu_teacher_center":
        if ("人工智能赋能教师发展现场会" not in parts["title"] or
                "国家智慧教育平台教师发展中心" not in text or
                "启动教师人工智能素养全覆盖培训" not in text):
            raise ParseError("教育部原文未确认教师发展中心与培训启动")
        result = resources(parts, "teacher_portal", "CN")
        parts["metadata"]["reference_url"] = TEACHER_CENTER_URL
        issues = parts["issues"]
        issues.append({"field": "course_catalog", "reason": "本条依据教育部上线公告，专区目录及课程字段待核实"})
        result.update(resource_type="learning_portal", validity="reference_only", hours=None, fee=None,
                      valid_until=None, audience="中小学教师", education_stages=["primary", "junior", "senior"],
                      summary="教育部现场会公告确认教师发展中心升级上线，并启动教师人工智能素养全覆盖培训。",
                      eligibility_note="教师发展中心入口。具体课程、开放范围和学习要求以平台公告为准。")
        return result

    if source_id == "cse_ai_seminar":
        if "第18届中小学信息技术教育研讨会" not in parts["title"]:
            raise ParseError("未确认中国教育学会研讨会原文")
        result = resources(parts, "training", "CN")
        deadline = re.search(r"网上报名截止日期[：:](20\d{2}年\d{1,2}月\d{1,2}日)", text)
        schedule = re.search(r"会议时间[：:](20\d{2})年(\d{1,2})月\d{1,2}日[—–至-](\d{1,2})日", text)
        if schedule:
            parts["metadata"]["activity_end"] = date_text(f"{schedule[1]}-{schedule[2]}-{schedule[3]}")
        cutoff = date_text(deadline[1]) if deadline else None
        fees = re.search(r"个人会员登录后交纳会议费(\d+)元/人.*?非会员交纳会议费(\d+)元/人", text)
        if deadline:
            parts["metadata"]["field_evidence"] = {
                "registration_deadline": [{"url": response.url, "quote": deadline.group(), "method": "html"}]
            }
        result.update(publisher="中国教育学会", audience="中小学信息科技教师及相关教育研究和管理人员",
                      education_stages=["primary", "junior", "senior"], hours=None,
                      fee=f"个人会员{fees[1]}元/人，非会员{fees[2]}元/人" if fees else None,
                      valid_until=cutoff, validity="dated" if cutoff else "unknown",
                      summary="原文公布研讨会专题报告、分论坛和案例分享安排，详细议程见主办方通知。",
                      eligibility_note="研讨会通知。参会条件和报名安排以主办方原文为准。")
        return result

    if "海南师范大学关于举办" not in parts["title"] or "教师AI赋能教学专题研修班" not in parts["title"]:
        raise ParseError("未确认海南师范大学人工智能专题研修通知")
    result = resources(parts, "training", "460000")
    fee = re.search(r"每位参训学员培训费(\d+(?:\.\d+)?)元", text)
    publication = BeautifulSoup(response.body, "html.parser").select_one(".arti_update")
    published = date_text(publication.get_text(strip=True)) if publication else parts["publication_date"]
    parts["publication_date"] = published
    schedule = re.search(r"四、研修时间和地点(.+?)五、研修方式", text)
    date_ranges = re.findall(r"(20\d{2})年(\d{1,2})月\d{1,2}日[—–至-]"
                             r"(?:(20\d{2})年)?(?:(\d{1,2})月)?(\d{1,2})日",
                             schedule[1] if schedule else "")
    ends = [date_text(f"{end_year or year}-{end_month or month}-{day}")
            for year, month, end_year, end_month, day in date_ranges]
    activity_end = max((end for end in ends if end), default=None)
    if activity_end:
        parts["metadata"]["activity_end"] = activity_end
    deadline = re.search(r"于(\d{1,2})月(\d{1,2})日前发送", text)
    session_years = {year for year, _, _, _, _ in date_ranges}
    valid_until = None
    if deadline and published and session_years == {published[:4]}:
        valid_until = date_text(f"{published[:4]}-{deadline[1]}-{deadline[2]}")
        parts["metadata"]["field_evidence"] = {
            "registration_deadline": [{"url": response.url, "quote": deadline.group(), "method": "html"}]
        }
    result.update(publisher="海南师范大学", audience="中小学管理者、骨干教研员及骨干教师，由单位选派",
                  hours=None, fee=f"{fee[1]}元/人" if fee else None, valid_until=valid_until,
                  validity="expired" if valid_until and valid_until < date.today().isoformat() else (
                      "dated" if valid_until else "unknown"),
                  eligibility_note="按单位报名，具体参训资格、日期与费用以学校原文为准。")
    return result
