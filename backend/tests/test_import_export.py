import io
from openpyxl import Workbook, load_workbook
from backend.scripts.seed_demo import seed_demo
from backend.app.extensions import db
from backend.app.models import Teacher

def upload(client,headers,text,kind="teachers",filename="sample.csv"):
    return client.post("/api/imports",headers=headers,data={"kind":kind,"file":(io.BytesIO(text if isinstance(text,bytes) else text.encode("utf-8-sig")),filename)},content_type="multipart/form-data")

def test_import_preview_commit_duplicates_and_exports(app,client,headers):
    with app.app_context(): seed_demo()
    text="教师编号,姓名,学校编号,学科编号,年级,教龄\nNEW0001,演示导入,1,1,7年级,3\nNEW0001,文件内重复,1,1,7年级,3\nBAD0001,错误教龄,1,1,7年级,-3"
    preview=upload(client,headers,text)
    assert preview.status_code==200,preview.json
    value=preview.json["data"]
    assert value["report"]["accepted"]==1 and value["report"]["duplicate"]==1 and value["report"]["rejected"]==1
    with app.app_context(): assert db.session.scalar(db.select(db.func.count()).select_from(Teacher))==500
    commit=client.post("/api/imports/"+value["id"]+"/commit",headers=headers)
    assert commit.status_code==200 and commit.json["data"]["report"]["committed"]==1
    assert client.post("/api/imports/"+value["id"]+"/commit",headers=headers).json["data"]["report"]["committed"]==1
    assert upload(client,headers,text).json["data"]["status"]=="committed"
    with app.app_context(): assert db.session.scalar(db.select(db.func.count()).select_from(Teacher))==501
    for kind in ["teachers","evaluations","index","quality","regions"]:
        result=client.get("/api/exports/"+kind,headers=headers)
        assert result.status_code==200,(kind,result.json if result.is_json else "")
        book=load_workbook(io.BytesIO(result.data),read_only=True)
        assert len(book.sheetnames)==2
    assert client.get("/api/templates/training?format=csv",headers=headers).status_code==200
    assert client.get("/api/templates/teachers",headers=headers).status_code==200
    assert client.get("/api/quality",headers=headers).json["data"]["totals"]["duplicate"]>=31
    assert upload(client,headers,b"not a workbook",filename="bad.xlsx").status_code==400
    assert upload(client,headers,"",filename="empty.csv").status_code==400
    assert upload(client,headers,"a",filename="bad.exe").status_code==400

def test_xlsx_sources_and_cross_role_scope(app,client,headers):
    with app.app_context(): seed_demo()
    book=Workbook();sheet=book.active;sheet.append(["teacher_code","month","count","observed"]);sheet.append(["DEMO0001","2026-11",0,True])
    stream=io.BytesIO();book.save(stream)
    for kind in ["smart_grading","smart_classroom","online_research","resource_log"]:
        preview=upload(client,headers,stream.getvalue(),kind,"logs.xlsx")
        assert preview.status_code==200,preview.json
        assert client.post("/api/imports/"+preview.json["data"]["id"]+"/commit",headers=headers).status_code==200
    result=client.get("/api/teachers/1?start_date=2026-11&end_date=2026-11",headers=headers)
    assert result.json["data"]["features"][1]==0
    def login(name): return {"Authorization":"Bearer "+client.post("/api/auth/login",json={"username":name,"password":"Demo@2026"}).json["data"]["token"]}
    local=login("school_admin");teacher=login("teacher");authority=login("authority")
    foreign=upload(client,local,"teacher_code,month,count,observed\nDEMO0002,2026-11,5,true","smart_grading")
    assert foreign.json["data"]["report"]["rejected"]==1
    assert client.get("/api/quality",headers=local).json["data"]["totals"]["total"]<1000
    assert client.get("/api/quality",headers=teacher).status_code==403
    assert client.get("/api/exports/teachers",headers=authority).status_code==403
    assert client.get("/api/exports/index?level=teacher",headers=authority).status_code==403
    assert client.get("/api/exports/regions",headers=authority).status_code==200
    hidden=upload(client,headers,"teacher_code,name,school_id,subject_id,grade,teaching_years\nPRIVATE,演示,1,1,7年级,2")
    assert client.post("/api/imports/"+hidden.json["data"]["id"]+"/commit",headers=local).status_code==404

def test_filters_and_no_data(client,headers):
    assert client.get("/api/dashboard?years_min=oops",headers=headers).status_code==400
    assert client.get("/api/dashboard?start_date=2026-11&end_date=2026-01",headers=headers).status_code==400
    assert client.get("/api/dashboard",headers=headers).json["data"]["kpis"]["average_score"] is None

def test_full_source_pipeline_and_zero_training(app,client,headers):
    from datetime import date
    from backend.app.models import Training
    with app.app_context(): seed_demo()
    def commit(text,kind):
        preview=upload(client,headers,text,kind)
        assert preview.status_code==200,preview.json
        value=client.post("/api/imports/"+preview.json["data"]["id"]+"/commit",headers=headers)
        assert value.status_code==200,value.json
        return value.json["data"]
    for kind in ["smart_grading","smart_classroom","online_research","resource_log"]:
        commit("teacher_code,month,count,observed\nDEMO0001,2026-11,20,true",kind)
    commit("teacher_code,month,scene0,scene1,scene2,scene3,scene4,scene5,observed\nDEMO0001,2026-11,1,1,1,0,0,0,true","ai_scene")
    commit("teacher_code,month,assessment_date,q1,q2,q3,q4,q5,q6,q7,q8\nDEMO0001,2026-11,2026-11-05,4,4,4,4,4,4,4,4","questionnaire")
    commit("teacher_code,month,measure_id,hours,completed,exam_score,observed\nDEMO0001,2026-11,1,6,true,85,true","training")
    result=client.get("/api/teachers/1?start_date=2026-11&end_date=2026-11",headers=headers)
    assert result.json["data"]["features"]==[50,100,75,97]
    assert abs(result.json["data"]["score"]-78.15)<1e-6
    commit("teacher_code,month,measure_id,hours,completed,exam_score,observed\nDEMO0002,2026-11,1,0,false,,true","training")
    zero=client.get("/api/teachers/2?start_date=2026-11&end_date=2026-11",headers=headers).json["data"]
    assert zero["features"][3]==0 and zero["trained"] is False
    with app.app_context():
        assert not db.session.scalar(db.select(Training).where(Training.teacher_id==2,Training.month_id==date(2026,11,1)))
