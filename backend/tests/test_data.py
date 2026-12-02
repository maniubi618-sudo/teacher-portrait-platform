from backend.app.extensions import db
from backend.app.models import Teacher, User, RawRecord, School
from backend.scripts.seed_demo import seed_demo
from backend.app.etl.cleaning import clean_monthly
from werkzeug.security import generate_password_hash

def test_cleaning_distinguishes_zero():
    row,issues=clean_monthly({"tool_count":0,"hours":0,"completed":False,"scenes":[0]*6,"answers":[3]*8})
    assert row["tool_count"]==0 and not issues
    row,issues=clean_monthly({"tool_count":-1,"hours":0,"completed":False,"scenes":[0]*6,"answers":None})
    assert row["tool_count"] is None and len(issues)==2

def test_seed_scope_and_crud(app,client,headers):
    with app.app_context():
        result=seed_demo()
        assert result["teachers"]==500
        assert seed_demo()["status"]=="skipped"
        assert db.session.scalar(db.select(db.func.count()).select_from(Teacher))==500
        assert db.session.scalar(db.select(db.func.count()).select_from(School))==24
        assert db.session.scalar(db.select(db.func.count()).select_from(RawRecord))>3000
        db.session.add(User(username="local",display_name="校内",role="admin",school_id=1,password_hash=generate_password_hash("local-pass")))
        db.session.commit()
    local=client.post("/api/auth/login",json={"username":"local","password":"local-pass"}).json["data"]["token"]
    local_headers={"Authorization":"Bearer "+local}
    own=client.get("/api/teachers",headers=local_headers).json["data"]
    assert own["total"]<500
    assert client.get("/api/teachers/2",headers=local_headers).status_code==404
    values={"code":"ADDED","name":"导入教师","school_id":2,"subject_id":1,"grade":"7年级","teaching_years":2}
    assert client.post("/api/teachers",json=values,headers=local_headers).status_code==403
    values["school_id"]=1
    created=client.post("/api/teachers",json=values,headers=local_headers)
    assert created.status_code==201
    tid=created.json["data"]["id"]
    detail=client.get("/api/teachers/"+str(tid),headers=local_headers).json["data"]
    assert detail["score"] is None
    values["name"]="已修改"
    assert client.put("/api/teachers/"+str(tid),json=values,headers=local_headers).status_code==200
    assert client.delete("/api/teachers/"+str(tid),headers=local_headers).status_code==200
    result=client.get("/api/dashboard",headers=headers)
    assert result.status_code==200
    assert result.json["data"]["kpis"]["teachers"]==500
    assert len(result.json["data"]["trend"])==6
    teacher=client.post("/api/auth/login",json={"username":"teacher","password":"Demo@2026"}).json["data"]["token"]
    assert client.get("/api/teachers",headers={"Authorization":"Bearer "+teacher}).json["data"]["total"]==1
    authority=client.post("/api/auth/login",json={"username":"authority","password":"Demo@2026"}).json["data"]["token"]
    assert client.get("/api/teachers",headers={"Authorization":"Bearer "+authority}).status_code==403
