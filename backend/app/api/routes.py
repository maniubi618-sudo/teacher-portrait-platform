from flask import Blueprint, request, g
from sqlalchemy import func
from ..extensions import db
from ..models import Teacher, School, Subject, Region
from ..utils.security import authenticated, require_roles
from ..utils.responses import success, ApiError
from ..services.data import (scoped_query, get_teacher, teacher_rows, permitted_school, integer,
    development_stage, bump_data_version, settings, parse_period)
from ..analytics.scoring import build_scores
from ..services.dashboard import dashboard

bp=Blueprint("business",__name__,url_prefix="/api")

def meta(rows=None):
    config=settings(); start,end,_=parse_period(request.args)
    return {"demo":any(r.get("demo") for r in rows) if rows is not None else True,
        "data_version":config["data_version"],"method_version":config["version"],"period":[str(start),str(end)],
        "sample_size":len(rows) if rows is not None else None,"missing_count":sum(r.get("score") is None for r in rows) if rows is not None else None}

def selected():
    teachers=list(db.session.scalars(scoped_query(params=request.args)))
    return teachers,build_scores(teachers,request.args,settings(),g.user.role=="researcher")

@bp.get("/filters")
@authenticated
def filters():
    teachers=list(db.session.scalars(scoped_query()))
    rows=teacher_rows(teachers)
    def options(key,id_key=None):
        return [{"id":k,"name":v} for k,v in sorted({(r[id_key] if id_key else r[key],r[key]) for r in rows},key=lambda x:str(x[1]))]
    return success({"schools":options("school","school_id"),"subjects":options("subject","subject_id"),"grades":options("grade"),
        "stages":options("stage"),"provinces":options("province","province_id"),"cities":options("city","city_id"),"districts":options("district","district_id"),
        "school_regions":[{"school_id":r["school_id"],"province":r["province_id"],"city":r["city_id"],"district":r["district_id"]} for r in {x["school_id"]:x for x in rows}.values()]})

@bp.get("/teachers")
@authenticated
def teachers_list():
    require_roles("admin","researcher","teacher")
    query=scoped_query(params=request.args)
    page=integer(request.args.get("page",1),"页码",1)
    size=integer(request.args.get("page_size",20),"每页数量",1,100)
    total=db.session.scalar(db.select(func.count()).select_from(query.subquery()))
    teachers=list(db.session.scalars(query.order_by(Teacher.id).offset((page-1)*size).limit(size)))
    rows=build_scores(teachers,request.args,settings(),g.user.role=="researcher")
    return success({"items":rows,"total":total,"page":page,"page_size":size},meta(rows))

@bp.get("/teachers/<int:teacher_id>")
@authenticated
def teacher_detail(teacher_id):
    teacher=get_teacher(teacher_id)
    row=build_scores([teacher],request.args,settings(),g.user.role=="researcher")[0]
    return success(row,meta([row]))

def validate_teacher(body):
    code=str(body.get("code","")).strip(); name=str(body.get("name","")).strip()
    if not code or not name or len(code)>40 or len(name)>80: raise ApiError("教师编号和名称为必填，且不得超过长度限制")
    school=permitted_school(body.get("school_id"))
    subject=integer(body.get("subject_id"),"学科",1)
    if not db.session.get(Subject,subject): raise ApiError("学科不存在")
    grade=str(body.get("grade","")).strip()
    if grade not in ["7年级","8年级","9年级"]: raise ApiError("当前版本演示年级为7、8、9年级")
    years=integer(body.get("teaching_years"),"教龄",0,50)
    return dict(code=code,name=name,school_id=school.id,subject_id=subject,grade=grade,teaching_years=years,stage=development_stage(years))

@bp.post("/teachers")
@authenticated
def create_teacher():
    require_roles("admin")
    values=validate_teacher(request.get_json(silent=True) or {})
    if db.session.scalar(db.select(Teacher).where(Teacher.code==values["code"])): raise ApiError("教师编号已存在",409)
    teacher=Teacher(**values,demo=False)
    db.session.add(teacher); bump_data_version(); db.session.commit()
    return success(teacher_rows([teacher])[0],status=201)

@bp.put("/teachers/<int:teacher_id>")
@authenticated
def update_teacher(teacher_id):
    teacher=get_teacher(teacher_id,write=True)
    values=validate_teacher(request.get_json(silent=True) or {})
    duplicate=db.session.scalar(db.select(Teacher).where(Teacher.code==values["code"],Teacher.id!=teacher_id))
    if duplicate: raise ApiError("教师编号已存在",409)
    for key,value in values.items(): setattr(teacher,key,value)
    bump_data_version(); db.session.commit()
    return success(teacher_rows([teacher])[0])

@bp.delete("/teachers/<int:teacher_id>")
@authenticated
def delete_teacher(teacher_id):
    teacher=get_teacher(teacher_id,write=True)
    teacher.active=False; bump_data_version(); db.session.commit()
    return success({"message":"已停用教师，历史数据保留"})

@bp.get("/dashboard")
@authenticated
def overview():
    teachers,rows=selected()
    return success(dashboard(rows,teachers,request.args,settings()),meta(rows))

# 分析端点统一复用权限内的事实数据与持久化分析快照。
from collections import Counter, defaultdict
from datetime import date
import uuid
import numpy as np
from ..models import AIScene, Questionnaire, TaskRecord, Recommendation, SystemSetting, Observation, Training, RawRecord, ImportBatch, Measure
from ..services.analysis import analysis_snapshot, reference_rows, regression_data
from ..services.dashboard import group_scores
from ..services.paths import generate_paths
from ..analytics.models import correlations, weighted_gini
from ..analytics.scoring import mean
from ..services.data import ensure_month
from backend.config import DIMENSIONS, SCENES
from ..analytics.spatial import map_resource, moran_analysis

@bp.get("/clusters")
@authenticated
def clusters():
    _,rows=selected()
    reference=reference_rows(g.user,request.args) if g.user.role=="teacher" else rows
    snapshot,run_id=analysis_snapshot(reference,request.args,g.user)
    result={**snapshot["cluster"],"sample_size":len(reference),"excluded_count":snapshot["excluded_count"],"run_id":run_id}
    if g.user.role=="teacher":
        result["membership"]={str(r["id"]):snapshot["membership"].get(str(r["id"])) for r in rows}
    return success(result,meta(rows))

@bp.get("/portraits/<int:teacher_id>")
@authenticated
def portrait(teacher_id):
    teacher=get_teacher(teacher_id)
    row=build_scores([teacher],request.args,settings(),g.user.role=="researcher")[0]
    comparison_teachers=list(db.session.scalars(scoped_query(reference=g.user.role=="teacher").where(Teacher.school_id==teacher.school_id)))
    comparison=build_scores(comparison_teachers,request.args,settings())
    snapshot,run_id=analysis_snapshot(comparison,request.args,g.user)
    return success({"teacher":row,"benchmark":[mean(r["features"][i] for r in comparison) for i in range(4)],
        "benchmark_name":"同校教师均值","benchmark_count":len(comparison),"cluster":snapshot["membership"].get(str(teacher.id)),
        "cluster_method":snapshot["cluster"],"run_id":run_id},meta([row]))

@bp.get("/regions")
@authenticated
def regions():
    _,rows=selected()
    level=request.args.get("level","province")
    if level not in ("province","city","district","school"): raise ApiError("区域层级无效")
    groups=group_scores(rows,level,level+"_id")
    groups.sort(key=lambda r:r["score"] if r["score"] is not None else -1,reverse=True)
    valid=[r for r in groups if r["score"] is not None]
    return success({"level":level,"items":groups,"gini":weighted_gini([r["score"] for r in valid],[r["valid_count"] for r in valid]),
        "gini_definition":"以区域有效教师人数加权，衡量区域均值之间的差异，不代表区域内部差异。",
        "map":map_resource(level),"moran":moran_analysis(groups,level)},meta(rows))

@bp.get("/scenarios")
@authenticated
def scenarios():
    _,rows=selected()
    ids=[r["id"] for r in rows]; by_id={r["id"]:r for r in rows}
    start,end,_=parse_period(request.args)
    records=list(db.session.scalars(db.select(AIScene).where(AIScene.teacher_id.in_(ids),AIScene.month_id>=start,AIScene.month_id<=end))) if ids else []
    counts=[0]*6; users=[set() for _ in range(6)]; flows=Counter(); subject_counts=defaultdict(lambda:[0]*6)
    for item in records:
        if item.count<=0: continue
        counts[item.scene]+=item.count; users[item.scene].add(item.teacher_id)
        subject=by_id[item.teacher_id]["subject"]
        flows[(subject,SCENES[item.scene])]+=item.count
        subject_counts[subject][item.scene]+=item.count
    observed=sum(r["evidence"]["observed"][0] for r in rows)
    observed_ids={r["id"] for r in rows if r["evidence"]["observed"][0]}
    items=[{"name":scene,"count":counts[i],"teachers":len(users[i]),"coverage":round(len(users[i]&observed_ids)/observed*100,2) if observed else None} for i,scene in enumerate(SCENES)]
    nodes=[{"name":"学科·"+subject} for subject in subject_counts]+[{"name":"场景·"+scene} for scene in SCENES]
    links=[{"source":"学科·"+subject,"target":"场景·"+scene,"value":count} for (subject,scene),count in flows.items()]
    words=[{"name":r["name"],"value":r["count"]} for r in items if r["count"]>0]+[{"name":subject+"应用","value":sum(values)} for subject,values in subject_counts.items()]
    return success({"items":items,"sankey":{"nodes":nodes,"links":links},"words":words,
        "subjects":[{"name":subject,"values":values} for subject,values in subject_counts.items()],
        "flow_definition":"连线值为学科教师在各场景的有效应用次数；同一教师可贡献多个场景，非独立人数或回归系数。","correlation":correlations([r["features"] for r in rows])},meta(rows))

@bp.get("/analysis/correlation")
@authenticated
def correlation():
    _,rows=selected()
    return success(correlations([r["features"] for r in rows]),meta(rows))

@bp.get("/analysis/regression")
@authenticated
def regression():
    teachers,rows=selected()
    if g.user.role=="teacher":
        teachers=list(db.session.scalars(scoped_query(params=request.args,reference=True)))
    return success(regression_data(teachers,request.args),meta(rows))

@bp.get("/development-index")
@authenticated
def development():
    _,rows=selected()
    level=request.args.get("level","school")
    if level not in ("province","city","district","school","teacher"): raise ApiError("指数层级无效")
    if g.user.role=="authority" and level=="teacher": raise ApiError("主管部门不开放教师级指数",403)
    reference=reference_rows(g.user,request.args) if g.user.role=="teacher" else rows
    snapshot,run_id=analysis_snapshot(reference,request.args,g.user)
    indexed=[{**r,"index":snapshot["indices"].get(str(r["id"]))} for r in rows]
    groups=defaultdict(list)
    for row in indexed:
        if row["index"] is not None:
            key=row["name"] if level=="teacher" else row[level]
            groups[key].append(row)
    items=[{"name":name,"value":mean(r["index"] for r in group),"count":len(group),
        "id":group[0]["id"] if level=="teacher" else group[0].get(level+"_id")} for name,group in groups.items()]
    return success({"method":snapshot["entropy"],"items":items,"run_id":run_id,"level":level,
        "complete_count":snapshot["complete_count"],"excluded_count":snapshot["excluded_count"],"dimensions":DIMENSIONS},meta(rows))

@bp.get("/teachers/<int:teacher_id>/recommendations")
@authenticated
def recommendations(teacher_id):
    teacher=get_teacher(teacher_id)
    row=build_scores([teacher],request.args,settings(),g.user.role=="researcher")[0]
    result=generate_paths(teacher,row)
    return success(result,meta([row]))

@bp.patch("/tasks/<int:task_id>")
@authenticated
def update_task(task_id):
    require_roles("teacher","admin")
    task=db.session.get(TaskRecord,task_id)
    if not task: raise ApiError("任务不存在",404)
    recommendation=db.session.get(Recommendation,task.recommendation_id)
    get_teacher(recommendation.teacher_id)
    body=request.get_json(silent=True) or {}
    status=body.get("status")
    if status not in ("pending","in_progress","completed"): raise ApiError("无效任务状态")
    note=str(body.get("note",""))
    if len(note)>500: raise ApiError("学习记录不得超过500字")
    from ..models import utcnow
    task.status=status; task.note=note; task.updated_at=utcnow()
    db.session.commit()
    return success({"id":task.id,"status":task.status,"message":"任务已更新，能力分数仍以实际测评和使用记录为依据"})

@bp.post("/questionnaires")
@authenticated
def submit_questionnaire():
    require_roles("teacher","admin")
    body=request.get_json(silent=True) or {}
    tid=integer(body.get("teacher_id",g.user.teacher_id),"教师编号",1)
    teacher=get_teacher(tid)
    answers=body.get("answers")
    if not isinstance(answers,list) or len(answers)!=8 or any(isinstance(x,bool) or not isinstance(x,int) or not 1<=x<=5 for x in answers):
        raise ApiError("请完整填写8道题，每题为1至5分的整数")
    try: assessment=date.fromisoformat(str(body.get("assessment_date","")))
    except ValueError: raise ApiError("测评日期格式无效")
    from datetime import datetime
    from zoneinfo import ZoneInfo
    if assessment>datetime.now(ZoneInfo("Asia/Shanghai")).date(): raise ApiError("测评日期不能晚于今天")
    params={"start_date":request.args.get("start_date","2026-05-01"),"end_date":request.args.get("end_date","2026-10-31")}
    before=build_scores([teacher],params,settings())[0]
    month=ensure_month(assessment)
    questionnaire=Questionnaire(teacher_id=teacher.id,month_id=month,assessment_date=assessment,answers=answers,source_key="online-"+uuid.uuid4().hex)
    db.session.add(questionnaire); bump_data_version(); db.session.commit()
    after=build_scores([teacher],params,settings())[0]
    return success({"id":questionnaire.id,"before":before["features"],"after":after["features"],
        "message":"自评已保存；只更新问卷自评维度。若测评日期不在当前时间窗，请调整时间筛选。"},meta([after]))

@bp.get("/settings")
@authenticated
def read_settings():
    return success({"config":settings(),"dimensions":DIMENSIONS,"scenes":SCENES,"notice":"权重、等级及推荐收益均为演示假设，不是实证验证标准。","optional_models":{"pysal":"缺少有效邻接矩阵，暂不可计算","semopy":"缺少经过论证的理论模型，使用规则推荐"}})

@bp.put("/settings")
@authenticated
def save_settings():
    require_roles("admin")
    if g.user.school_id or g.user.region_id: raise ApiError("只有全局管理员可修改系统计算口径",403)
    body=request.get_json(silent=True) or {}; config=settings()
    def valid_weights(key,length):
        values=body.get(key)
        if not isinstance(values,list) or len(values)!=length or any(isinstance(x,bool) or not isinstance(x,(float,int)) or not np.isfinite(x) or x<0 for x in values) or abs(sum(values)-1)>1e-6:
            raise ApiError(key+"必须是非负且和为1的权重数组")
        return values
    config["weights"]=valid_weights("weights",4)
    config["recommendation_weights"]=valid_weights("recommendation_weights",5)
    thresholds=body.get("thresholds")
    if not isinstance(thresholds,list) or len(thresholds)!=3 or any(not isinstance(x,(int,float)) or isinstance(x,bool) or not np.isfinite(x) for x in thresholds) or not 100>=thresholds[0]>thresholds[1]>thresholds[2]>=0:
        raise ApiError("等级阈值必须为0—100内严格递减的3个数")
    config["thresholds"]=thresholds
    for key in ("monthly_usage_target","training_hours_target"):
        try: value=float(body.get(key))
        except (TypeError,ValueError): raise ApiError("目标值必须为正数")
        if not np.isfinite(value) or not 0<value<=10000: raise ApiError("目标值必须在0—10000之间")
        config[key]=value
    config["version"]+=1
    db.session.get(SystemSetting,1).payload=config
    db.session.commit()
    return success({"config":config,"message":"计算版本已更新，后续请求将按新口径重新计算"})

@bp.get("/metadata/metrics")
@authenticated
def metrics():
    return success({"dimensions":DIMENSIONS,"formula":"S=0.30A+0.25F+0.25Q+0.20T（当前权重以设置为准）",
        "definitions":[
            "A：有效AI场景数/6×100。场景源完整观测且没有活动才记零。",
            "F：有效次数/(月目标×月份数)×100，最高100分。数据按整月统计。",
            "Q：(8题五级量表均值−1)/4×100，取时间窗内最近一次有效问卷。",
            "T：学时达成率×50%＋完成率×30%＋已完成考核均值/100×20%，再乘100。未参加且观测完整为零；已完成但缺考核为缺失。"],
        "limitations":["综合分要求四维齐全；学校/地区均值显示有效人数与覆盖率。","熵权发展指数使用比较样本的离散程度赋权，与能力评价分不同。","月度指标、基尼、模型和推荐均为演示分析，不构成因果证据。","自评量表为演示问卷，未经信效度实证检验。"]})

from ..services.importing import KINDS, preview_file, batch_view, commit_batch, template_data
from ..services.exporting import file_response

@bp.get("/import-types")
@authenticated
def import_types():
    require_roles("admin")
    return success([{"id":key,"name":value} for key,value in KINDS.items()])

@bp.post("/imports")
@authenticated
def import_preview():
    require_roles("admin")
    upload=request.files.get("file")
    if not upload: raise ApiError("请选择上传文件")
    return success(preview_file(upload,request.form.get("kind","teachers")))

@bp.post("/imports/<batch_id>/commit")
@authenticated
def import_commit(batch_id):
    require_roles("admin")
    batch=db.session.get(ImportBatch,batch_id)
    if not batch or batch.uploader_id!=g.user.id: raise ApiError("批次不存在或无权提交",404)
    return success(commit_batch(batch))

@bp.get("/templates/<kind>")
@authenticated
def template_download(kind):
    require_roles("admin")
    return file_response(template_data(kind),KINDS.get(kind,"导入")+"模板",request.args.get("format","xlsx") if request.args.get("format")=="csv" else "xlsx",
        ["模板示例为虚构数据；请替换教师编号、学校和学科编号后使用。","工具数据必须分别导入四类来源；仅当四类均完整时工具频率才可评价。",
         "observed=true表示该教师该月该来源完整，确认无活动填0；不完整数据不能填0。","培训observed=true表示提供该教师该月完整培训来源。日期与时间筛选采用月度口径。"])

def quality_payload():
    allowed={t.id for t in db.session.scalars(scoped_query())}
    global_admin=g.user.role=="admin" and not g.user.school_id and not g.user.region_id
    batches=list(db.session.scalars(db.select(ImportBatch).order_by(ImportBatch.created_at.desc())))
    result=[];problems=[];totals={"total":0,"accepted":0,"repaired":0,"duplicate":0,"rejected":0,"issues":0}
    for batch in batches:
        records=list(db.session.scalars(db.select(RawRecord).where(RawRecord.batch_id==batch.id)))
        visible=[r for r in records if global_admin or batch.uploader_id==g.user.id or r.payload.get("teacher_id") in allowed]
        if not visible: continue
        counts={state:sum(r.state==state for r in visible) for state in ("accepted","repaired","duplicate","rejected")}
        for state,count in counts.items(): totals[state]+=count
        totals["total"]+=len(visible);totals["issues"]+=sum(len(r.issues) for r in visible)
        result.append({"id":batch.id,"filename":batch.filename,"kind":KINDS.get(batch.kind,batch.kind),"status":batch.status,
            "created_at":batch.created_at.isoformat(),"rows":len(visible),**counts})
        for raw in visible:
            if raw.issues and len(problems)<100:
                problems.append({"batch":batch.filename,"row":raw.row_number,"state":raw.state,"issues":raw.issues,"teacher_id":raw.payload.get("teacher_id")})
    return {"totals":totals,"batches":result[:50],"problems":problems,"notice":"统计当前账号权限内的原始行与本人上传批次，不受图表时间筛选影响。"}

@bp.get("/quality")
@authenticated
def quality():
    require_roles("admin")
    return success(quality_payload())

@bp.get("/exports/<kind>")
@authenticated
def export_data(kind):
    format="csv" if request.args.get("format")=="csv" else "xlsx"
    config=settings();notes=["模拟演示数据与用户导入资料须按实际来源区分；模拟数据不代表真实调研。",
        "数据版本："+str(config["data_version"])+"；计算版本："+str(config["version"]),
        "时间窗："+str(parse_period(request.args)[:2]),"评价分采用设定权重；熵权指数是当前参照样本的相对指数。",
        "推荐收益为规则评分；任务完成不自动加分；相关不代表因果。"]
    if kind=="quality":
        require_roles("admin")
        payload=quality_payload()
        rows=[{"文件":p["batch"],"行号":p["row"],"状态":p["state"],"问题":p["issues"]} for p in payload["problems"]]
        return file_response(rows,"数据质量报告",format,notes)
    if kind=="paths":
        require_roles("admin","researcher","teacher")
        teacher=get_teacher(integer(request.args.get("teacher_id",g.user.teacher_id),"教师",1))
        row=build_scores([teacher],request.args,config,g.user.role=="researcher")[0]
        paths=generate_paths(teacher,row)
        rows=[{"教师":row["name"],"措施":path["title"],"能力维度":path["dimension_name"],"优先级":path["priority"],"学时":path["hours"],
            "推荐理由":path["reason"],"预期目标":path["goal"],"阶段":task["title"],"完成状态":task["status"],"反馈":task["note"],"来源":"规则推荐；预期收益未经实证验证"}
            for path in paths["paths"] for task in path["tasks"]]
        return file_response(rows,"个性化提升路径",format,notes)
    teachers,rows=selected()
    if kind in ("teachers","evaluations"):
        require_roles("admin","researcher","teacher")
        output=[{"教师编号":r["code"],"名称":r["name"],"学校":r["school"],"省份":r["province"],"城市":r["city"],"区县":r["district"],
            "学科":r["subject"],"年级":r["grade"],"教龄":r["teaching_years"],"阶段":r["stage"],
            **{DIMENSIONS[i]:r["features"][i] for i in range(4)},"能力评价分":r["score"],"等级":r["level"],"数据来源":"模拟演示" if r["demo"] else "用户维护，来源待核验"} for r in rows]
        return file_response(output,"教师能力统计",format,notes)
    if kind=="index":
        level=request.args.get("level","school")
        if level not in ("province","city","district","school","teacher"): raise ApiError("指数层级无效")
        if g.user.role=="authority" and level=="teacher": raise ApiError("主管部门不开放教师明细导出",403)
        reference=reference_rows(g.user,request.args) if g.user.role=="teacher" else rows
        snapshot,_=analysis_snapshot(reference,request.args,g.user)
        groups=defaultdict(list)
        for row in rows:
            value=snapshot["indices"].get(str(row["id"]))
            if value is not None: groups[row["name"] if level=="teacher" else row[level]].append(value)
        return file_response([{"比较对象":name,"综合发展指数":mean(values),"有效人数":len(values),"口径":"当前同一参照样本的教师熵权指数均值"} for name,values in groups.items()],"综合发展指数",format,notes)
    if kind=="regions":
        return file_response([{"区域":r["name"],"人数":r["count"],"有效人数":r["valid_count"],"能力评价均分":r["score"]} for r in group_scores(rows,"province","province_id")],"区域能力统计",format,notes)
    raise ApiError("导出类型无效")
