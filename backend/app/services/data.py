from calendar import monthrange
from datetime import date
from flask import g
from sqlalchemy import or_
from ..extensions import db
from ..models import Teacher, School, Subject, Region, SystemSetting, TimeDimension
from ..utils.responses import ApiError
from backend.config import DEFAULT_SETTINGS

STAGES = ["入职适应", "专业成长", "经验积累", "资深发展"]

def development_stage(years):
    return STAGES[0 if years <= 3 else 1 if years <= 10 else 2 if years <= 20 else 3]

def settings():
    row = db.session.get(SystemSetting, 1)
    return {**DEFAULT_SETTINGS, **(row.payload if row else {})}

def bump_data_version():
    row = db.session.get(SystemSetting, 1)
    config = settings()
    config["data_version"] += 1
    if row: row.payload = config
    else: db.session.add(SystemSetting(id=1, payload=config))

def parse_period(params):
    try:
        start = date.fromisoformat(str(params.get("start_date") or "2026-05-01")[:7] + "-01")
        end_month = date.fromisoformat(str(params.get("end_date") or "2026-10-31")[:7] + "-01")
        end = end_month.replace(day=monthrange(end_month.year, end_month.month)[1])
    except (TypeError, ValueError):
        raise ApiError("时间必须为 YYYY-MM 或 YYYY-MM-DD")
    if start > end or (end.year-start.year)*12 + end.month-start.month > 59:
        raise ApiError("时间范围无效，最多支持60个月")
    months, cursor = [], start
    while cursor <= end:
        months.append(cursor)
        cursor = date(cursor.year + (cursor.month == 12), cursor.month % 12 + 1, 1)
    return start, end, months

def ensure_month(day):
    first = day.replace(day=1)
    if not db.session.get(TimeDimension, first):
        db.session.add(TimeDimension(id=first, year=first.year, month=first.month, label=first.strftime("%Y-%m")))
        db.session.flush()
    return first

def descendants(region_id):
    regions = list(db.session.scalars(db.select(Region)))
    if not any(r.id == region_id for r in regions):
        return []
    result = {region_id}
    while True:
        newer = result | {r.id for r in regions if r.parent_id in result}
        if newer == result: return list(result)
        result = newer

def integer(value, label, low=0, high=1000000):
    try:
        number = float(value)
        if not number.is_integer(): raise ValueError
        value = int(number)
    except (ValueError, TypeError, OverflowError):
        raise ApiError(label + "必须为整数")
    if not low <= value <= high: raise ApiError(label + "超出有效范围")
    return value

def scoped_query(user=None, params=None, reference=False):
    user, params = user or g.user, params or {}
    query = db.select(Teacher).join(School).where(Teacher.active.is_(True))
    if user.role == "teacher":
        own = db.session.get(Teacher, user.teacher_id)
        if not own or not own.active: return query.where(Teacher.id == -1)
        query = query.where(Teacher.school_id == own.school_id) if reference else query.where(Teacher.id == own.id)
    elif user.role == "admin":
        if user.school_id: query = query.where(Teacher.school_id == user.school_id)
        elif user.region_id: query = query.where(School.region_id.in_(descendants(user.region_id)))
    elif user.role in ("researcher", "authority"):
        if not user.region_id: return query.where(Teacher.id == -1)
        query = query.where(School.region_id.in_(descendants(user.region_id)))
    else: return query.where(Teacher.id == -1)
    for key in ("region_id", "province", "city", "district"):
        if params.get(key):
            query = query.where(School.region_id.in_(descendants(str(params[key]))))
    for key, column in (("school_id", Teacher.school_id), ("subject_id", Teacher.subject_id)):
        if params.get(key) not in (None, ""):
            query = query.where(column == integer(params[key], key, 1))
    for key, column in (("grade", Teacher.grade), ("stage", Teacher.stage)):
        if params.get(key): query = query.where(column == str(params[key]))
    if params.get("years_min") not in (None, ""): query = query.where(Teacher.teaching_years >= integer(params["years_min"], "教龄下限", 0, 50))
    if params.get("years_max") not in (None, ""): query = query.where(Teacher.teaching_years <= integer(params["years_max"], "教龄上限", 0, 50))
    if params.get("years_min") not in (None,"") and params.get("years_max") not in (None,"") and int(params["years_min"])>int(params["years_max"]):
        raise ApiError("教龄下限不能大于上限")
    if params.get("search"):
        term = "%" + str(params["search"]).strip() + "%"
        query = query.where(or_(Teacher.code.ilike(term), Teacher.name.ilike(term))) if user.role == "admin" else query.where(Teacher.code.ilike(term))
    return query

def get_teacher(teacher_id, write=False):
    if g.user.role == "authority": raise ApiError("主管部门仅可查看汇总数据", 403)
    teacher = db.session.scalar(scoped_query().where(Teacher.id == teacher_id))
    if not teacher: raise ApiError("教师不存在或超出权限范围", 404)
    if write and g.user.role != "admin": raise ApiError("只有管理员可维护教师资料", 403)
    return teacher

def geography(school, regions):
    district = regions.get(school.region_id)
    city = regions.get(district.parent_id) if district else None
    province = regions.get(city.parent_id) if city else None
    return {"district": district.name if district else "", "district_id": district.id if district else "",
            "city": city.name if city else "", "city_id": city.id if city else "",
            "province": province.name if province else "", "province_id": province.id if province else ""}

def teacher_rows(teachers, anonymize=False):
    schools = {x.id:x for x in db.session.scalars(db.select(School))}
    subjects = {x.id:x.name for x in db.session.scalars(db.select(Subject))}
    regions = {x.id:x for x in db.session.scalars(db.select(Region))}
    return [{"id":t.id, "code":t.code, "name":("匿名教师"+str(t.id).zfill(4)) if anonymize else t.name,
             "school_id":t.school_id, "school":schools[t.school_id].name,
             "subject_id":t.subject_id, "subject":subjects[t.subject_id], "grade":t.grade,
             "teaching_years":t.teaching_years, "stage":t.stage, "demo":t.demo,
             **geography(schools[t.school_id], regions)} for t in teachers]

def permitted_school(school_id):
    school = db.session.get(School, integer(school_id, "学校", 1))
    if not school: raise ApiError("学校不存在")
    user = g.user
    if user.role != "admin" or (user.school_id and school.id != user.school_id) or (user.region_id and school.region_id not in descendants(user.region_id)):
        raise ApiError("无权管理目标学校", 403)
    return school
