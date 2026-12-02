from datetime import datetime,timezone
from flask import Blueprint,request,g
from ..extensions import db
from ..models import PublicSource,CollectionSchedule,CollectionRun,PublicDocumentVersion
from ..utils.security import authenticated
from ..utils.responses import success,ApiError
from ..services.data import integer
from ..services.exporting import file_response
from ..collection.pipeline import require_global,enqueue
from ..collection.http import canonical_url,FetchError
from ..collection.scheduling import validate_schedule,next_due,runtime_status
from ..collection.queries import public_statistics,public_resources
bp=Blueprint("collection",__name__,url_prefix="/api")

def iso(value):return value.isoformat()+"Z" if value else None
def source_dict(source):
    return {key:getattr(source,key) for key in ["id","name","kind","region_code","entry_urls","discovery_urls","enabled","availability","last_error","parser_version","public_version"]}|{"last_success":iso(source.last_success)}
def schedule_dict(schedule):
    return {key:getattr(schedule,key) for key in ["source_id","enabled","frequency","hour","minute","weekday","timezone"]}|{"next_run_at":iso(schedule.next_run_at)}
def run_dict(run,detail=False):
    report=run.report if detail else {key:value for key,value in run.report.items() if key in ("discovered","processed","new","updated","unchanged","failed","quality_issues","coverage","error")}
    if detail:
        report={**report,"pages":[dict(page) for page in report.get("pages",[])]}
        for page in report["pages"]:
            version=db.session.get(PublicDocumentVersion,page.get("version_id")) if page.get("version_id") else None
            if version:
                page.update({"quality_details":version.issues,"extraction_scope":version.metadata_json.get("extraction_scope","HTML正文"),
                    "raw_hash":version.raw_hash,"parser_version":version.parser_version})
    return {"id":run.id,"source_id":run.source_id,"trigger":run.trigger,"status":run.status,"stage":run.stage,
        "created_at":iso(run.created_at),"started_at":iso(run.started_at),"finished_at":iso(run.finished_at),"report":report,"parent_id":run.parent_id}

@bp.get("/collection/sources")
@authenticated
def sources():
    require_global(g.user)
    return success({"items":[source_dict(source) for source in db.session.scalars(db.select(PublicSource).order_by(PublicSource.id))],"runtime":runtime_status()})

@bp.patch("/collection/sources/<source_id>")
@authenticated
def edit_source(source_id):
    require_global(g.user);source=db.session.get(PublicSource,source_id)
    if not source:raise ApiError("来源不存在",404)
    body=request.get_json() or {}
    if "enabled" in body:
        if type(body["enabled"]) is not bool:raise ApiError("启用状态无效")
        source.enabled=body["enabled"]
    for key in ("entry_urls","discovery_urls"):
        if key in body:
            urls=body[key]
            if not isinstance(urls,list) or len(urls)>20 or any(not isinstance(url,str) or len(url)>2048 for url in urls):raise ApiError("来源地址须为最多20条URL")
            try:urls=list(dict.fromkeys(canonical_url(url,source.hosts) for url in urls))
            except (FetchError,ValueError) as exc:raise ApiError(str(exc))
            setattr(source,key,urls)
    if not source.enabled:
        schedule=db.session.get(CollectionSchedule,source.id)
        if schedule:schedule.enabled=False;schedule.next_run_at=None
    elif not source.entry_urls and not source.discovery_urls:raise ApiError("启用来源至少需要一个详情或目录入口")
    db.session.commit()
    return success(source_dict(source))

@bp.get("/collection/schedules")
@authenticated
def schedules():
    require_global(g.user)
    return success({"items":[schedule_dict(row) for row in db.session.scalars(db.select(CollectionSchedule))]})

@bp.route("/collection/schedules/<source_id>",methods=["GET","PUT"])
@authenticated
def schedule(source_id):
    require_global(g.user);source=db.session.get(PublicSource,source_id);row=db.session.get(CollectionSchedule,source_id)
    if not source or not row:raise ApiError("来源尚未初始化",404)
    if request.method=="PUT":
        values=validate_schedule(request.get_json() or {})
        if values["enabled"] and not source.enabled:raise ApiError("请先启用来源")
        for key,value in values.items():setattr(row,key,value)
        row.owner_id=g.user.id
        row.updated_at=datetime.now(timezone.utc).replace(tzinfo=None)
        row.next_run_at=next_due(row) if row.enabled else None
        db.session.commit()
    return success(schedule_dict(row))

@bp.route("/collection/runs",methods=["GET","POST"])
@authenticated
def runs():
    require_global(g.user)
    if request.method=="POST":
        ids=(request.get_json() or {}).get("source_ids")
        if not isinstance(ids,list) or not 1<=len(ids)<=20 or any(not isinstance(i,str) for i in ids):raise ApiError("请选择1—20个登记来源")
        for sid in ids:
            source=db.session.get(PublicSource,sid)
            if not source or not source.enabled:raise ApiError("来源不存在或尚未启用："+sid)
        result=[]
        for sid in dict.fromkeys(ids):
            run,created=enqueue(sid,g.user);result.append({**run_dict(run),"created":created})
        return success({"items":result,"runtime":runtime_status()},status=202)
    page=integer(request.args.get("page",1),"页码",1);size=integer(request.args.get("page_size",15),"每页数量",1,100)
    query=db.select(CollectionRun)
    if request.args.get("source_id"):query=query.where(CollectionRun.source_id==request.args["source_id"])
    total=db.session.scalar(db.select(db.func.count()).select_from(query.subquery()))
    items=db.session.scalars(query.order_by(CollectionRun.created_at.desc()).offset((page-1)*size).limit(size))
    return success({"items":[run_dict(row) for row in items],"total":total,"runtime":runtime_status()})

@bp.get("/collection/runs/<run_id>")
@authenticated
def run_detail(run_id):
    require_global(g.user);run=db.session.get(CollectionRun,run_id)
    if not run:raise ApiError("任务不存在",404)
    return success(run_dict(run,True))

@bp.post("/collection/runs/<run_id>/retry")
@authenticated
def retry(run_id):
    require_global(g.user);parent=db.session.get(CollectionRun,run_id)
    if not parent:raise ApiError("任务不存在",404)
    if parent.status not in ("failed","partial","interrupted"):raise ApiError("仅失败、部分成功或中断任务可重试")
    run,created=enqueue(parent.source_id,g.user,"retry",parent=parent)
    return success({**run_dict(run),"created":created},status=202)

@bp.get("/collection/status")
@authenticated
def collector_status():
    require_global(g.user);return success(runtime_status())

@bp.get("/public/statistics")
@authenticated
def statistics_api():
    return success(public_statistics(g.user,request.args),{"data_origin":"official_public"})

@bp.get("/public/resources")
@authenticated
def resources_api():
    return success(public_resources(g.user,request.args),{"data_origin":"official_public"})

@bp.get("/public/exports/<kind>")
@authenticated
def export_public(kind):
    fmt="csv" if request.args.get("format")=="csv" else "xlsx"
    notes=["官方公开资料；与模拟教师数据分开存储，不代表个人数字化能力。","缺失字段不补零；单位换算不增加原始统计精度。","发布日期、统计年度、采集时间与原始来源均可追溯。"]
    if kind=="statistics":
        payload=public_statistics(g.user,request.args)
        scope = request.args.get("scope", "region")
        if scope not in ("region", "counties"):
            raise ApiError("导出范围无效")
        if scope == "counties" and not payload["coverage"]["listed_areas"]:
            raise ApiError("当前账号不可查看该范围", 403)
        fields = payload["county_details"] if scope == "counties" else payload["items"]
        status_labels = {"preliminary": "初步统计数", "partly_preliminary": "公报部分数据为初步统计",
                         "yearbook": "年鉴原表", "unspecified": "原文未说明", "missing": "缺项", "withheld": "原值待核实或口径不同"}
        source_labels = {"yearbook": "统计年鉴", "county_bulletin": "市县统计公报", "bulletin": "统计公报"}
        rows = [{
            "地区": row.get("name", payload["region_name"]), "年度": payload["year"],
            "学段": payload["stage_name"], "指标": row["metric_name"], "规范值": row["value"],
            "单位": row["unit"], "原值": row.get("raw_value"), "原单位": row.get("raw_unit"),
            "来源类型": source_labels.get(row.get("source_type")), "统计状态": status_labels.get(row["statistic_status"]),
            "状态依据": row.get("statistic_status_evidence"), "证据": row.get("evidence"),
            "证据链接": row.get("evidence_url"), "来源": row.get("url"), "原文版本": row.get("version_id"),
            "采集时间": row.get("collected_at"), "说明": row.get("note"),
        } for row in fields]
    elif kind=="resources":
        payload=public_resources(g.user,{**request.args.to_dict(),"page":1,"page_size":100},all_rows=True)
        rows=[{"标题":r["title"],"类型":r["type"],"机构":r["publisher"],"适用对象":r["audience"],"适用区域":r["applicable_region"],
            "发布日期":r["publication_date"],"成文/生成日期":r['document_date'],"正文落款日期":r.get("signature_date"),"总学时":r['hours'],"可选课时":str(r.get('duration_options') or ''),
            "费用原文":r['fee'],"目录视频节数":len(r.get('learning_units') or []),"视频秒数（非认定学时）":r.get('video_seconds'),
            "有效期":r["valid_until"],"活动结束":r.get('activity_end'),"状态":r["validity"],"来源":r["url"],
            "附件原文":'；'.join(a['url'] for a in r.get('attachments',[])),
            "学习入口":r.get("reference_url"),"采集时间":r["collected_at"],"适用性说明":r["eligibility_note"]} for r in payload["items"]]
    elif kind=='digital':
        from ..collection.queries import public_digital
        payload=public_digital(g.user,request.args)
        rows=[{'指标':r['name'],'数值':r['value'],'单位':r['unit'],'限定词':r['qualifier'],'时间窗':r['period'],'证据':r['evidence'],'来源':r['url'],'说明':r['note']} for r in payload['items']]
    elif kind=='research':
        from ..collection.queries import public_research
        from ..models import OpenResearchRecord
        payload=public_research(g.user,request.args);rows=[]
        for dataset in payload['items']:
            for record in db.session.scalars(db.select(OpenResearchRecord).where(OpenResearchRecord.dataset_id==dataset['id']).order_by(OpenResearchRecord.row_number)):
                rows.append({'样本来源':dataset['url'],'对象':dataset['population'],'许可':dataset['licence'],'原CSV行号':record.row_number,**record.values})
        notes=['外部开放科研样本（非政府统计、非海南教师），与本校模拟数据分开存储。','条目含义未充分提供，不合成平台四维分数。']+[d['attribution'] for d in payload['items']]
        notes += [d['summary']['range_check'] for d in payload['items']]
    else:raise ApiError("公开资料导出类型无效")
    return file_response(rows,("外部开放科研样本_" if kind=='research' else "官方公开教育资料_")+kind,fmt,notes)

@bp.get('/public/digital-indicators')
@authenticated
def digital_indicators_api():
    from ..collection.queries import public_digital
    return success(public_digital(g.user,request.args),{'data_origin':'official_public'})

@bp.get('/public/research-datasets')
@authenticated
def research_datasets_api():
    from ..collection.queries import public_research
    return success(public_research(g.user,request.args),{'data_origin':'open_research'})
