from backend.scripts.seed_demo import seed_demo
from backend.app.extensions import db
from backend.app.models import Evaluation, IndexResult, PortraitResult, Questionnaire

def test_analysis_path_and_reassessment(app,client,headers):
    with app.app_context(): seed_demo()
    for endpoint in ["/clusters","/regions","/scenarios","/analysis/correlation","/analysis/regression","/development-index"]:
        r=client.get("/api"+endpoint,headers=headers)
        assert r.status_code==200,(endpoint,r.json)
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count()).select_from(Evaluation))==500
        assert db.session.scalar(db.select(db.func.count()).select_from(PortraitResult))>100
        assert db.session.scalar(db.select(db.func.count()).select_from(IndexResult))>100
    own_headers={"Authorization":"Bearer "+client.post("/api/auth/login",json={"username":"teacher","password":"Demo@2026"}).json["data"]["token"]}
    assert client.get("/api/portraits/2",headers=own_headers).status_code==404
    detail=client.get("/api/portraits/1",headers=own_headers)
    assert detail.status_code==200
    paths=client.get("/api/teachers/1/recommendations",headers=own_headers)
    assert paths.status_code==200 and paths.json["data"]["paths"]
    task=paths.json["data"]["paths"][0]["tasks"][0]["id"]
    before=client.get("/api/teachers/1",headers=own_headers).json["data"]["features"]
    assert client.patch("/api/tasks/"+str(task),headers=own_headers,json={"status":"completed","note":"已完成学习"}).status_code==200
    assert client.get("/api/teachers/1",headers=own_headers).json["data"]["features"]==before
    again=client.get("/api/teachers/1/recommendations",headers=own_headers)
    assert again.json["data"]["paths"][0]["tasks"][0]["status"]=="completed"
    survey=client.post("/api/questionnaires",headers=own_headers,json={"teacher_id":1,"assessment_date":"2026-10-31","answers":[5]*8})
    assert survey.status_code==200
    assert survey.json["data"]["after"][2]==100
    assert [survey.json["data"]["after"][i] for i in (0,1,3)]==[before[i] for i in (0,1,3)]
    assert client.post("/api/questionnaires",headers=own_headers,json={"teacher_id":2,"assessment_date":"2026-10-31","answers":[5]*8}).status_code==404
    foreign=client.get("/api/teachers/2/recommendations",headers=headers).json["data"]["paths"]
    if foreign:
        assert client.patch("/api/tasks/"+str(foreign[0]["tasks"][0]["id"]),headers=own_headers,json={"status":"completed"}).status_code==404

def test_config_validation(client,headers):
    current=client.get("/api/settings",headers=headers).json["data"]["config"]
    assert client.put("/api/settings",headers=headers,json={**current,"weights":[1,1,1,1]}).status_code==400
    result=client.put("/api/settings",headers=headers,json=current)
    assert result.status_code==200 and result.json["data"]["config"]["version"]==2
