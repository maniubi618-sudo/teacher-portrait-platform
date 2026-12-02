import re
from datetime import datetime
from zoneinfo import ZoneInfo
from ..extensions import db
from ..models import PublicSource,PublicDocument,PublicDocumentVersion,PublicStatistic,PublicResource,Teacher,School,Region,Subject,PublicArea,PublicRegionalStatistic,PublicDigitalIndicator,OpenResearchDataset,OpenResearchRecord
from ..utils.responses import ApiError
from ..services.data import integer,scoped_query
from .parsers import STAGES,METRICS
from .pipeline import global_admin
from .yearbooks import CITIES, area_id

REGION_NAMES={"CN":"全国","460000":"海南省"}
def allowed_regions(user):
    if global_admin(user):return ["CN","460000"]
    region=user.region_id
    school_id=user.school_id
    if user.role=="teacher":
        teacher=db.session.get(Teacher,user.teacher_id)
        school_id=teacher.school_id if teacher else None
    if school_id:
        school=db.session.get(School,school_id);region=school.region_id if school else None
    while region:
        if region=="460000":return ["CN","460000"]
        parent=db.session.get(Region,region);region=parent.parent_id if parent else None
    return ["CN"]

def version_meta(version,doc,source):
    return {"source":source.name,"source_id":source.id,"url":doc.url,"title":doc.title,"version_id":version.id,
        "parser_version":version.parser_version,"publication_date":version.publication_date,"document_date":version.document_date,
        "collected_at":version.collected_at.isoformat()+"Z","checked_at":doc.checked_at.isoformat()+"Z",
        "content_hash":version.content_hash,"raw_hash":version.raw_hash,"issues":version.issues,
        "attachments":version.metadata_json.get("attachments",[]),"last_success":source.last_success.isoformat()+"Z" if source.last_success else None,
        "source_status":source.availability,"source_error":source.last_error,"extraction_scope":version.metadata_json.get("extraction_scope","HTML正文"),
        "listing_url":version.metadata_json.get("listing_evidence",{}).get("listing_url"),
        **{key:version.metadata_json.get(key) for key in ("pdf_artifacts","field_evidence","activity_end","duration_options","learning_units","video_seconds","acquisition_mode","original_downloaded_at","reference_url","signature_date")}}

COUNTY_NAMES = {area_id(name): name for name in CITIES if name != "三沙市"}
SCALE_METRICS = ("schools", "teachers", "students")


def statistic_entry(row, version, document, source):
    source_type = {"yearbook": "yearbook", "county_bulletin": "county_bulletin"}.get(source.kind, "bulletin")
    metadata = version.metadata_json
    evidence_url = document.url
    if row.evidence:
        page = re.match(r"PDF第(\d+)页", row.evidence)
        if page:
            evidence_url += "#page=" + page[1]
        elif row.evidence.startswith("原图第"):
            image = next((item for item in metadata.get("attachments", []) if item.get("title") == "教育章节原图"), None)
            if image:
                evidence_url = image["url"]
    return {
        "year": row.stat_year, "education_stage": row.education_stage, "metric": row.metric,
        "metric_name": METRICS[row.metric], "value": float(row.value) if row.value is not None else None,
        "unit": row.unit, "raw_value": row.raw_value, "raw_unit": row.raw_unit,
        "evidence": row.evidence, "evidence_url": evidence_url, "note": row.note, "source_type": source_type,
        "statistic_status": ("withheld" if row.raw_value is not None else "missing") if row.value is None else
            metadata.get("statistic_status", "yearbook" if source_type == "yearbook" else "unspecified"),
        "statistic_status_evidence": metadata.get("statistic_status_evidence"),
        **version_meta(version, document, source),
    }


def current_statistics(model, stage, regions):
    query = db.select(model, PublicDocumentVersion, PublicDocument, PublicSource).join(
        PublicDocumentVersion, model.version_id == PublicDocumentVersion.id
    ).join(PublicDocument, PublicDocumentVersion.document_id == PublicDocument.id).join(
        PublicSource, PublicDocument.source_id == PublicSource.id
    ).where(PublicDocument.current_version_id == PublicDocumentVersion.id,
            model.region_code.in_(regions), model.education_stage == stage
    ).order_by(PublicDocumentVersion.collected_at, PublicDocumentVersion.id)
    return db.session.execute(query)


def preferred_field(entries, county):
    if not entries:
        return None
    def priority(entry):
        preferred = "yearbook" if county else "bulletin"
        return entry["value"] is not None, entry["source_type"] == preferred, entry["version_id"]

    return max(entries, key=priority)


def missing_field(metric):
    return {"metric": metric, "metric_name": METRICS[metric], "value": None,
            "unit": "学生/教师" if metric == "student_teacher_ratio" else "所" if metric == "schools" else "人",
            "source_type": None, "statistic_status": "missing",
            "note": "该年度未取得此字段", "evidence": None}


def county_comparison(regional_rows, year, metric):
    by_county = {}
    yearbook_versions = {key: {} for key in METRICS}
    for row, version, document, source in regional_rows:
        if row.stat_year != year or row.region_code not in COUNTY_NAMES:
            continue
        entry = statistic_entry(row, version, document, source)
        by_county.setdefault((row.region_code, row.metric), []).append(entry)
        if source.kind == "yearbook" and row.value is not None:
            by_version = yearbook_versions[row.metric].setdefault(version.id, {})
            by_version[row.region_code] = entry

    details, comparison = [], []
    counts = dict.fromkeys(METRICS, 0)
    for code, name in COUNTY_NAMES.items():
        fields = {key: preferred_field(by_county.get((code, key), []), county=True) or missing_field(key)
                  for key in METRICS}
        for key, field in fields.items():
            counts[key] += field["value"] is not None
        details.append({"region": code, "name": name, **fields[metric]})
        if any(field["value"] is not None for field in fields.values()):
            source = next(field for field in fields.values() if field["value"] is not None)
            comparison.append({"region": code, "name": name, "url": source["url"], "version_id": source["version_id"],
                               **{key: fields[key]["value"] for key in SCALE_METRICS}})

    versions = yearbook_versions.get(metric, {})
    complete_version = max((version for version, facts in versions.items() if facts.keys() == COUNTY_NAMES.keys()), default=None)
    chart = [] if complete_version is None else [
        {"region": code, "name": name, "value": versions[complete_version][code]["value"]}
        for code, name in COUNTY_NAMES.items()
    ]
    return details, comparison, counts, {"version_id": complete_version, "items": chart}


def public_statistics(user, args):
    allowed = allowed_regions(user)
    counties = COUNTY_NAMES if "460000" in allowed else {}
    names = {**REGION_NAMES, **counties}
    region = args.get("region", "460000" if counties else "CN")
    if region not in allowed and region not in counties:
        raise ApiError("当前账号不可查看该范围", 403)
    stage = args.get("education_stage", "junior")
    if stage not in STAGES:
        raise ApiError("学段无效")
    year = integer(args.get("year", 2025), "统计年度", 2023, datetime.now(ZoneInfo("Asia/Shanghai")).year)
    metric = args.get("county_metric", "teachers")
    if metric not in METRICS:
        raise ApiError("统计指标无效")

    regional_rows = list(current_statistics(PublicRegionalStatistic, stage, [region, *counties]))
    entries = {}
    for row, version, document, source in [*regional_rows, *current_statistics(PublicStatistic, stage, [region])]:
        if row.region_code == region:
            key = row.stat_year, row.metric
            entries.setdefault(key, []).append(statistic_entry(row, version, document, source))
    selected = {key: preferred_field(values, county=region in counties) for key, values in entries.items()}
    trend = {}
    for (stat_year, key), entry in selected.items():
        trend.setdefault(stat_year, {"year": stat_year, **dict.fromkeys(METRICS)})[key] = entry["value"]

    items = []
    for key in METRICS:
        item = selected.get((year, key)) or missing_field(key)
        alternatives = [entry for entry in entries.get((year, key), [])
                        if entry["value"] is not None and entry["version_id"] != item.get("version_id")]
        items.append({**item, "alternative_sources": alternatives})

    details, comparison, counts, ranking = county_comparison(regional_rows, year, metric) if counties else (
        [], [], {}, {"version_id": None, "items": []})
    return {
        "origin": "official_public", "region": region, "region_name": names[region], "year": year,
        "education_stage": stage, "stage_name": STAGES[stage],
        "regions": [{"id": key, "name": REGION_NAMES[key]} for key in allowed] + [
            {"id": code, "name": "海南 · " + name, "level": "yearbook_area"} for code, name in counties.items()
        ],
        "years": sorted({2023, 2024, 2025, *trend}, reverse=True),
        "stages": [{"id": key, "name": name} for key, name in STAGES.items()],
        "items": items, "trend": [trend[y] for y in sorted(trend)], "regional_comparison": comparison,
        "available_years": sorted((y for y, row in trend.items() if any(row[k] is not None for k in METRICS)), reverse=True),
        "county_metric": metric, "county_details": details, "county_ranking": ranking,
        "coverage": {"listed_areas": len(counties), "metric_counts": counts,
                     "area_note": "核查范围为原年鉴所列18个市县。"},
        "notice": "市县明细优先使用同口径年鉴原值。全国与省级保留公报原值及年鉴补充来源。生师比采用原文明示值。",
    }


def public_resources(user,args,all_rows=False):
    teacher=None
    if args.get("teacher_id") not in (None,""):
        if user.role=="authority":raise ApiError("主管部门仅可查看汇总资料",403)
        teacher=db.session.scalar(scoped_query(user).where(Teacher.id==integer(args["teacher_id"],"教师编号",1)))
        if not teacher:raise ApiError("教师不存在或超出权限范围",404)
    elif user.role=="teacher":teacher=db.session.get(Teacher,user.teacher_id)
    target_regions=allowed_regions(user);target_stage=None
    if teacher:
        school=db.session.get(School,teacher.school_id);region=school.region_id if school else None
        target_regions=["CN"]
        while region:
            if region=="460000":target_regions.append("460000");break
            parent=db.session.get(Region,region);region=parent.parent_id if parent else None
        grade=teacher.grade
        if grade in [str(i)+"年级" for i in range(1,7)]:target_stage="primary"
        elif grade in [str(i)+"年级" for i in range(7,10)]:target_stage="junior"
        elif grade in ["高一","高二","高三","10年级","11年级","12年级"]:target_stage="senior"
    query=db.select(PublicResource,PublicDocumentVersion,PublicDocument,PublicSource).join(
        PublicDocumentVersion,PublicResource.version_id==PublicDocumentVersion.id).join(
        PublicDocument,PublicDocumentVersion.document_id==PublicDocument.id).join(PublicSource,PublicDocument.source_id==PublicSource.id).where(
        PublicDocument.current_version_id==PublicDocumentVersion.id)
    if args.get("type"):
        if args["type"] not in ("policy","training_notice","training_report","learning_resource","learning_portal"):raise ApiError("资源类型无效")
        query=query.where(PublicResource.resource_type==args["type"])
    allowed=allowed_regions(user)
    if not global_admin(user):query=query.where(PublicResource.applicable_region.in_(allowed))
    records=list(db.session.execute(query.order_by(PublicDocumentVersion.collected_at.desc(),PublicResource.id.desc())))
    today=datetime.now(ZoneInfo("Asia/Shanghai")).date().isoformat()
    dimension=integer(args["dimension"],"能力维度",0,3) if args.get("dimension") not in (None,"") else None
    eligible_only=args.get("eligible") in ("true","1",True)
    selected=[]
    for resource,version,doc,source in records:
        if dimension is not None and dimension not in resource.dimensions:continue
        activity_end=version.metadata_json.get("activity_end")
        expired=bool(resource.valid_until and resource.valid_until<today)
        ended=bool(activity_end and activity_end<today)
        applicable=resource.applicable_region in target_regions and (not target_stage or not resource.education_stages or target_stage in resource.education_stages)
        if teacher:
            subject=db.session.get(Subject,teacher.subject_id)
            # 仅匹配标题明确限定的学科；AI通用培训不等同于信息科技学科专属。
            aliases={"语文":["语文"],"数学":["数学"],"英语":["英语"],"物理":["物理","理化生"],"化学":["化学","理化生"],"生物":["生物","理化生"],"历史":["历史"],"地理":["地理"],"体育":["体育"],"信息科技":["信息技术教育研讨会","信息科技教师"]}
            named={key for key,words in aliases.items() if any(word in doc.title for word in words)}
            if named and subject and subject.name not in named:applicable=False
        if eligible_only and (not applicable or expired or ended or resource.resource_type=="training_report"):continue
        selected.append({"id":resource.id,"type":resource.resource_type,"publisher":resource.publisher,
            "applicable_region":resource.applicable_region,"audience":resource.audience,"education_stages":resource.education_stages,
            "topics":resource.topics,"dimensions":resource.dimensions,"hours":resource.hours,"fee":resource.fee,
            "valid_until":resource.valid_until,"validity":"expired" if expired else "event_ended" if ended else resource.validity,
            "summary":resource.summary,"eligibility_note":resource.eligibility_note,"applicable":applicable,**version_meta(version,doc,source)})
    page=integer(args.get("page",1),"页码",1);size=integer(args.get("page_size",20),"每页数量",1,100)
    return {"items":selected if all_rows else selected[(page-1)*size:page*size],"total":len(selected),"origin":"official_public",
        "notice":"公开通知与政策仅供参考；不是已完成培训，不计入个人能力评价，适用对象以原文为准。"}

def public_digital(user,args):
    query=db.select(PublicDigitalIndicator,PublicDocumentVersion,PublicDocument,PublicSource).join(
        PublicDocumentVersion,PublicDigitalIndicator.version_id==PublicDocumentVersion.id).join(
        PublicDocument,PublicDocument.current_version_id==PublicDocumentVersion.id).join(PublicSource,PublicDocument.source_id==PublicSource.id)
    allowed=allowed_regions(user);items=[]
    for row,version,doc,source in db.session.execute(query.order_by(PublicDigitalIndicator.year.desc())):
        if row.region_code not in allowed:continue
        if args.get('year') and row.year!=integer(args['year'],'年度',2023,2100):continue
        items.append({**{key:getattr(row,key) for key in ['id','key','name','year','period','unit','qualifier','evidence','note']},
            'value':float(row.value),'region':row.region_code,**version_meta(version,doc,source)})
    return {'items':items,'origin':'official_public','notice':'公开报道的时间窗和统计口径分别保留；人次、人数、点击量不能相互替代，不推算海南覆盖率或教师能力。'}

def public_research(user,args):
    query=db.select(OpenResearchDataset,PublicDocumentVersion,PublicDocument,PublicSource).join(
        PublicDocumentVersion,OpenResearchDataset.version_id==PublicDocumentVersion.id).join(
        PublicDocument,PublicDocument.current_version_id==PublicDocumentVersion.id).join(PublicSource,PublicDocument.source_id==PublicSource.id)
    items=[]
    for row,version,doc,source in db.session.execute(query):
        preview=list(db.session.scalars(db.select(OpenResearchRecord).where(OpenResearchRecord.dataset_id==row.id).order_by(OpenResearchRecord.row_number).limit(5)))
        items.append({**{key:getattr(row,key) for key in ['id','name','population','licence','licence_url','attribution','sample_count','expected_count','description','files','summary']},
            **version_meta(version,doc,source),'origin':'open_research','preview':[{'sample':'外部样本'+str(p.row_number).zfill(4),'values':p.values} for p in preview]})
    return {'items':items,'origin':'open_research','notice':'外部公开科研样本，独立于海南与本校模拟教师。只作原题号描述统计；不合成本平台四维得分、不声称本地推荐效果。'}
