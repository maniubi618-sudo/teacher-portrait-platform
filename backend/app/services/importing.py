"""文件接入服务：原始行留存、字段映射、校验预览、幂等提交。"""
import io
import hashlib
import uuid
import zipfile
from datetime import date
import pandas as pd
from flask import g
from ..extensions import db
from ..models import Teacher, Subject, ToolUsage, AIScene, Questionnaire, Training, Measure, Observation, ImportBatch, RawRecord
from ..services.data import integer, permitted_school, development_stage, get_teacher, ensure_month, bump_data_version
from ..etl.cleaning import valid_number
from ..utils.responses import ApiError
from backend.config import SCENES

KINDS={"teachers":"教师资料","smart_grading":"智能批阅日志","smart_classroom":"智慧课堂日志",
    "online_research":"在线教研日志","resource_log":"数字资源日志","ai_scene":"AI场景记录","questionnaire":"自评问卷","training":"培训记录"}
TOOL_KINDS=["smart_grading","smart_classroom","online_research","resource_log"]
ALIASES={"教师编号":"teacher_code","姓名":"name","教师名称":"name","学校编号":"school_id","学科编号":"subject_id","年级":"grade",
    "教龄":"teaching_years","月份":"month","有效次数":"count","测评日期":"assessment_date","措施编号":"measure_id",
    "培训学时":"hours","完成状态":"completed","考核成绩":"exam_score","完整观测":"observed",
    **{f"题{i}":f"q{i}" for i in range(1,9)},**{name:f"scene{i}" for i,name in enumerate(SCENES)}}

def boolean(value,label="布尔字段"):
    if value in (True,1,"1","true","True","是","已完成"): return True
    if value in (False,0,"0","false","False","否","未完成"): return False
    raise ApiError(label+"须为true/false、1/0或是/否")

def month_value(value):
    try: return date.fromisoformat(str(value).strip()[:7]+"-01").isoformat()
    except ValueError: raise ApiError("月份格式须为YYYY-MM")

def teacher_values(row):
    code=str(row.get("teacher_code") or row.get("code") or "").strip()
    name=str(row.get("name") or "").strip()
    if not code or len(code)>40 or not name or len(name)>80: raise ApiError("教师编号、名称为必填且须符合长度限制")
    school=permitted_school(row.get("school_id"))
    subject=integer(row.get("subject_id"),"学科编号",1)
    if not db.session.get(Subject,subject): raise ApiError("学科编号不存在")
    grade=str(row.get("grade") or "").strip()
    if grade not in ("7年级","8年级","9年级"): raise ApiError("年级须为7年级、8年级或9年级")
    years=integer(row.get("teaching_years"),"教龄",0,50)
    return {"code":code,"name":name,"school_id":school.id,"subject_id":subject,"grade":grade,"teaching_years":years,"stage":development_stage(years)}

def validate_row(kind,original):
    row={ALIASES.get(str(key).strip(),str(key).strip()):value.strip() if isinstance(value,str) else value for key,value in original.items()}
    issues=[]
    if kind=="teachers":
        cleaned=teacher_values(row)
        existing=db.session.scalar(db.select(Teacher).where(Teacher.code==cleaned["code"]))
        if existing:
            # 不泄露既有教师资料，也不通过导入覆盖已有档案。
            return cleaned,"duplicate",[{"field":"teacher_code","reason":"编号已存在，跳过，不覆盖原资料"}]
        return cleaned,"accepted",issues
    code=str(row.get("teacher_code") or "").strip()
    teacher=db.session.scalar(db.select(Teacher).where(Teacher.code==code))
    if not teacher: raise ApiError("教师编号不存在")
    get_teacher(teacher.id,write=True)
    cleaned={"teacher_id":teacher.id,"month":month_value(row.get("month"))}
    month=date.fromisoformat(cleaned["month"])
    if kind in TOOL_KINDS:
        cleaned["count"]=integer(row.get("count"),"有效次数",0,1000)
        cleaned["observed"]=boolean(row.get("observed"),"完整观测")
        if not cleaned["observed"]: raise ApiError("不完整日志不作为标准月度事实，请补齐后导入")
        duplicate=db.session.scalar(db.select(ToolUsage.id).where(ToolUsage.teacher_id==teacher.id,ToolUsage.month_id==month,ToolUsage.source==kind))
    elif kind=="ai_scene":
        cleaned["counts"]=[integer(row.get(f"scene{i}"),SCENES[i]+"次数",0,1000) for i in range(6)]
        cleaned["observed"]=boolean(row.get("observed"),"完整观测")
        if not cleaned["observed"]: raise ApiError("场景月度数据未完整观测")
        duplicate=db.session.scalar(db.select(AIScene.id).where(AIScene.teacher_id==teacher.id,AIScene.month_id==month))
    elif kind=="questionnaire":
        cleaned["answers"]=[integer(row.get(f"q{i}"),f"题{i}",1,5) for i in range(1,9)]
        try: assessment=date.fromisoformat(str(row.get("assessment_date"))[:10])
        except ValueError: raise ApiError("测评日期格式须为YYYY-MM-DD")
        if assessment.replace(day=1)!=month: raise ApiError("问卷月份与测评日期不一致")
        cleaned["assessment_date"]=assessment.isoformat()
        candidates=db.session.scalars(db.select(Questionnaire).where(Questionnaire.teacher_id==teacher.id,Questionnaire.assessment_date==assessment))
        duplicate=next((q.id for q in candidates if q.answers==cleaned["answers"]),None)
    elif kind=="training":
        cleaned["measure_id"]=integer(row.get("measure_id"),"措施编号",1)
        if not db.session.get(Measure,cleaned["measure_id"]): raise ApiError("措施编号不存在")
        if not valid_number(row.get("hours"),0,200): raise ApiError("培训学时须为0—200")
        cleaned["hours"]=float(row["hours"]);cleaned["completed"]=boolean(row.get("completed"),"完成状态")
        cleaned["exam_score"]=None
        if cleaned["completed"]:
            if not valid_number(row.get("exam_score"),0,100): raise ApiError("已完成课程须提供0—100的考核成绩")
            cleaned["exam_score"]=float(row["exam_score"])
        cleaned["observed"]=boolean(row.get("observed"),"完整观测")
        if not cleaned["observed"]: raise ApiError("培训月度数据未完整观测")
        duplicate=db.session.scalar(db.select(Training.id).where(Training.teacher_id==teacher.id,Training.month_id==month,Training.measure_id==cleaned["measure_id"]))
    else: raise ApiError("不支持的数据类型")
    if any(isinstance(original.get(key),str) and str(original.get(key)).strip()!=str(original.get(key)) for key in original):
        issues.append({"field":"text","reason":"已去除首尾空白"})
    return cleaned,("duplicate" if duplicate else "repaired" if issues else "accepted"),issues

def natural_key(kind,cleaned):
    if kind=="teachers": return (kind,cleaned["code"])
    key=(kind,cleaned["teacher_id"],cleaned["month"])
    if kind=="training": key+=(cleaned["measure_id"],)
    if kind=="questionnaire": key+=(cleaned["assessment_date"],tuple(cleaned["answers"]))
    return key

def batch_view(batch):
    raws=list(db.session.scalars(db.select(RawRecord).where(RawRecord.batch_id==batch.id).order_by(RawRecord.row_number)))
    return {"id":batch.id,"filename":batch.filename,"kind":batch.kind,"kind_name":KINDS.get(batch.kind,batch.kind),"status":batch.status,
        "report":batch.report,"rows":[{"row":r.row_number,"state":r.state,"issues":r.issues,"data":r.cleaned or r.payload} for r in raws[:100]],
        "preview_limit":100}

def preview_file(upload,kind):
    if kind not in KINDS: raise ApiError("数据类型无效")
    filename=(upload.filename or "").replace("\\","/").split("/")[-1][:255]
    extension=filename.rsplit(".",1)[-1].lower()
    if extension not in ("csv","xlsx"): raise ApiError("仅支持CSV和XLSX文件；旧版XLS请另存为XLSX")
    content=upload.read()
    if not content: raise ApiError("上传文件为空")
    digest=hashlib.sha256(content).hexdigest();scope_key="user:"+str(g.user.id)
    previous=db.session.scalar(db.select(ImportBatch).where(ImportBatch.file_hash==digest,ImportBatch.kind==kind,ImportBatch.scope_key==scope_key))
    if previous: return batch_view(previous)
    try:
        if extension=="xlsx":
            with zipfile.ZipFile(io.BytesIO(content)) as archive:
                if sum(x.file_size for x in archive.infolist())>200*1024*1024: raise ApiError("Excel解压体积过大")
            frame=pd.read_excel(io.BytesIO(content),engine="openpyxl",dtype=object,keep_default_na=False)
        else:
            try: text=content.decode("utf-8-sig")
            except UnicodeDecodeError: text=content.decode("gb18030")
            frame=pd.read_csv(io.StringIO(text),dtype=object,keep_default_na=False)
    except ApiError: raise
    except Exception: raise ApiError("文件无法解析，请检查编码、格式或是否损坏")
    if frame.empty: raise ApiError("文件没有数据行")
    if len(frame)>50000 or len(frame.columns)>64: raise ApiError("单次最多50000行、64列")
    batch=ImportBatch(id=uuid.uuid4().hex,filename=filename,file_hash=digest,kind=kind,scope_key=scope_key,uploader_id=g.user.id,status="preview",report={})
    db.session.add(batch);db.session.flush()
    report={"total":len(frame),"accepted":0,"repaired":0,"duplicate":0,"rejected":0,"committed":0}
    seen=set()
    for number,row in enumerate(frame.to_dict(orient="records"),2):
        payload={str(k):None if pd.isna(v) else v.item() if hasattr(v,"item") else v.isoformat() if hasattr(v,"isoformat") else v for k,v in row.items()}
        try:
            cleaned,state,issues=validate_row(kind,payload)
            key=natural_key(kind,cleaned)
            if key in seen: state="duplicate";issues=[{"field":"record","reason":"文件内重复记录"}]
            seen.add(key)
        except ApiError as exc: cleaned=None;state="rejected";issues=[{"field":"row","reason":exc.message}]
        report[state]+=1
        db.session.add(RawRecord(batch_id=batch.id,row_number=number,payload=payload,cleaned=cleaned,issues=issues,state=state))
    batch.report=report;db.session.commit()
    return batch_view(batch)

def commit_batch(batch):
    if batch.status=="committed": return batch_view(batch)
    raws=list(db.session.scalars(db.select(RawRecord).where(RawRecord.batch_id==batch.id).order_by(RawRecord.row_number)))
    inserted=0
    for raw in raws:
        if raw.state not in ("accepted","repaired"): continue
        try: cleaned,state,issues=validate_row(batch.kind,raw.payload)
        except ApiError as exc:
            raw.state="rejected";raw.issues=[{"field":"row","reason":exc.message}];continue
        if state=="duplicate": raw.state="duplicate";continue
        if batch.kind=="teachers":
            db.session.add(Teacher(**cleaned,demo=False))
        else:
            tid=cleaned["teacher_id"];month=ensure_month(date.fromisoformat(cleaned["month"]))
            observation=db.session.scalar(db.select(Observation).where(Observation.teacher_id==tid,Observation.month_id==month))
            if not observation:
                observation=Observation(teacher_id=tid,month_id=month,tools_observed=False,scenes_observed=False,training_observed=False)
                db.session.add(observation);db.session.flush()
            if batch.kind in TOOL_KINDS:
                db.session.add(ToolUsage(teacher_id=tid,month_id=month,source=batch.kind,count=cleaned["count"]))
                db.session.flush()
                existing=set(db.session.scalars(db.select(ToolUsage.source).where(ToolUsage.teacher_id==tid,ToolUsage.month_id==month)))
                observation.tools_observed=all(source in existing for source in TOOL_KINDS)
            elif batch.kind=="ai_scene":
                for scene,count in enumerate(cleaned["counts"]): db.session.add(AIScene(teacher_id=tid,month_id=month,scene=scene,count=count))
                observation.scenes_observed=True
            elif batch.kind=="questionnaire":
                db.session.add(Questionnaire(teacher_id=tid,month_id=month,assessment_date=date.fromisoformat(cleaned["assessment_date"]),
                    answers=cleaned["answers"],source_key=batch.file_hash+":"+str(raw.row_number)))
            elif batch.kind=="training":
                if cleaned["hours"]>0 or cleaned["completed"]:
                    db.session.add(Training(teacher_id=tid,month_id=month,measure_id=cleaned["measure_id"],hours=cleaned["hours"],
                    completed=cleaned["completed"],exam_score=cleaned["exam_score"]))
                observation.training_observed=True
        raw.cleaned=cleaned;inserted+=1
        db.session.flush()
    report={"total":len(raws),"accepted":sum(r.state=="accepted" for r in raws),"repaired":sum(r.state=="repaired" for r in raws),
        "duplicate":sum(r.state=="duplicate" for r in raws),"rejected":sum(r.state=="rejected" for r in raws),"committed":inserted}
    batch.report=report;batch.status="committed"
    if inserted: bump_data_version()
    db.session.commit()
    return batch_view(batch)

def template_data(kind):
    if kind not in KINDS: raise ApiError("模板类型无效")
    if kind=="teachers": return [{"teacher_code":"SAMPLE0001","name":"演示导入教师","school_id":1,"subject_id":1,"grade":"7年级","teaching_years":3}]
    common={"teacher_code":"DEMO0001","month":"2026-11"}
    if kind in TOOL_KINDS: return [{**common,"count":12,"observed":True}]
    if kind=="ai_scene": return [{**common,**{f"scene{i}":1 if i<3 else 0 for i in range(6)},"observed":True}]
    if kind=="questionnaire": return [{**common,"assessment_date":"2026-11-05",**{f"q{i}":3 for i in range(1,9)}}]
    return [{**common,"measure_id":1,"hours":6,"completed":True,"exam_score":85,"observed":True}]
