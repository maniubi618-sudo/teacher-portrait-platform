import hashlib
from datetime import datetime,timedelta
from types import SimpleNamespace
from sqlalchemy import func
from backend.app.extensions import db
from backend.app.models import (User,PublicSource,PublicDocumentVersion,PublicStatistic,PublicResource,CollectionRun,CollectionSchedule,CollectorRuntime,SystemSetting,Region)
from backend.app.collection.sources import SOURCE_SEEDS, initialize_sources
from backend.app.collection.pipeline import enqueue,execute_run,recover_interrupted
from backend.app.collection.http import FetchResult,FetchError
from backend.app.collection.scheduling import next_due,tick_schedules,runtime_status

HTML="""<html><head><meta name="ArticleTitle" content="2025年全国教育事业发展统计公报"></head><body><div class="TRS_Editor">
<p>（二）初中</p><p>全国共有普通初中50000所，在校学生5500万人，专任教师420万人，生师比13.1:1。</p>
<p>本页为离线单元测试样例，不是实时官方统计；所有数字只用于验证解析与数据库事务。</p></div></body></html>""".encode()

class FakeClient:
    warnings=[]
    def __init__(self,body=HTML,fail=None):self.body=body;self.fail=fail;self.calls=[]
    def fetch(self,url,conditional=None):
        self.calls.append(url)
        if self.fail and self.fail in url:raise FetchError("test failure",503)
        return FetchResult(url,200,self.body,{"Content-Type":"text/html"})
    def close(self):pass

def prepare(app,tmp_path):
    app.config["PUBLIC_RAW_DIR"]=str(tmp_path)
    initialize_sources()
    source=db.session.get(PublicSource,"moe_statistics")
    source.entry_urls=["https://www.moe.gov.cn/one.html"];source.discovery_urls=[]
    db.session.commit()
    return source,db.session.scalar(db.select(User).where(User.username=="admin"))

def test_idempotence_revision_and_private_version_unchanged(app,tmp_path):
    with app.app_context():
        source,user=prepare(app,tmp_path);baseline=db.session.get(SystemSetting,1).payload.copy()
        first,created=enqueue(source.id,user)
        duplicate,created_again=enqueue(source.id,user)
        assert duplicate.id==first.id and not created_again
        execute_run(first.id,FakeClient())
        assert first.status=="succeeded"
        assert db.session.scalar(db.select(func.count()).select_from(PublicStatistic))==4
        second,_=enqueue(source.id,user);execute_run(second.id,FakeClient())
        assert second.status=="no_updates" and second.report["unchanged"]==1
        assert db.session.scalar(db.select(func.count()).select_from(PublicDocumentVersion))==1
        third,_=enqueue(source.id,user);execute_run(third.id,FakeClient(HTML.replace(b"50000",b"51000")))
        assert third.report["updated"]==1
        assert db.session.scalar(db.select(func.count()).select_from(PublicDocumentVersion))==2
        assert db.session.get(SystemSetting,1).payload==baseline

def test_partial_retry_only_failed_pages_and_recovery(app,tmp_path):
    with app.app_context():
        source,user=prepare(app,tmp_path)
        source.entry_urls=["https://www.moe.gov.cn/one.html","https://www.moe.gov.cn/two.html"];db.session.commit()
        run,_=enqueue(source.id,user);execute_run(run.id,FakeClient(fail="two"))
        assert run.status=="partial" and run.report["failed"]==1
        retry,_=enqueue(source.id,user,"retry",parent=run)
        client=FakeClient();execute_run(retry.id,client)
        assert client.calls==["https://www.moe.gov.cn/two.html"]
        another,_=enqueue(source.id,user);another.status="running";db.session.commit()
        assert recover_interrupted()==1 and another.status=="interrupted" and another.active_slot is None

def test_schedules_china_timezone_restart_coalescing(app,tmp_path):
    with app.app_context():
        source,user=prepare(app,tmp_path)
        row=db.session.get(CollectionSchedule,source.id);row.hour=8;row.minute=15;row.frequency="daily"
        assert next_due(row,datetime(2026,11,6,0,0))==datetime(2026,11,6,0,15)
        row.frequency="weekly";row.weekday=0
        assert next_due(row,datetime(2026,11,6,0,0))==datetime(2026,11,9,0,15)
        row.enabled=True;row.owner_id=user.id;row.next_run_at=datetime(2026,10,1);db.session.commit()
        assert tick_schedules(datetime(2026,11,6))==1
        assert tick_schedules(datetime(2026,11,6))==0
        assert db.session.scalar(db.select(func.count()).select_from(CollectionRun))==1
        assert row.next_run_at>datetime(2026,11,6)

def test_collection_api_and_source_whitelist(app,client,headers,tmp_path):
    with app.app_context():prepare(app,tmp_path)
    assert client.get("/api/collection/sources",headers=headers).status_code==200
    assert client.patch("/api/collection/sources/moe_statistics",headers=headers,json={"entry_urls":["https://127.0.0.1/x"]}).status_code==400
    assert client.put("/api/collection/schedules/moe_statistics",headers=headers,json={"enabled":True,"frequency":"daily","hour":30,"minute":0}).status_code==400
    assert client.put("/api/collection/schedules/moe_statistics",headers=headers,json={"enabled":True,"frequency":"daily","hour":8,"minute":5}).status_code==200
    created=client.post("/api/collection/runs",headers=headers,json={"source_ids":["moe_statistics"]})
    assert created.status_code==202 and not created.json["data"]["runtime"]["online"]
    with app.app_context():
        db.session.add(Region(id="440000",name="广东省",level="province"));db.session.commit()
        user=db.session.scalar(db.select(User).where(User.username=="admin"));user.role="authority";user.region_id="440000";db.session.commit()
    assert client.get("/api/collection/sources",headers=headers).status_code==403
    assert client.get("/api/public/statistics?region=460000",headers=headers).status_code==403
    assert client.get("/api/public/statistics?region=CN",headers=headers).status_code==200

def test_additive_init_preserves_sources_and_disabled_plans(app,tmp_path):
    with app.app_context():
        source,user=prepare(app,tmp_path)
        url=source.entry_urls.copy()
        assert initialize_sources()==0
        assert source.entry_urls==url
        assert all(not r.enabled for r in db.session.scalars(db.select(CollectionSchedule)))
        assert db.session.scalar(db.select(func.count()).select_from(PublicSource))==len(SOURCE_SEEDS)
        run,_=enqueue(source.id,user);execute_run(run.id,FakeClient())
        source.last_success and db.session.commit()
        versions=db.session.scalar(db.select(func.count()).select_from(PublicDocumentVersion))
        failed,_=enqueue(source.id,user);execute_run(failed.id,FakeClient(b'<html>blocked</html>'))
        assert failed.status=='failed'
        assert db.session.scalar(db.select(func.count()).select_from(PublicDocumentVersion))==versions
        assert source.last_success is not None and source.availability=='error'

def test_public_resources_do_not_make_local_courses_eligible(app,client,headers,tmp_path):
    with app.app_context():
        source,user=prepare(app,tmp_path)
        source=db.session.get(PublicSource,'ncet_training');source.discovery_urls=[];source.entry_urls=['https://teta.ncet.edu.cn/one']
        db.session.commit()
        body=('<html><meta name="ArticleTitle" content="关于举办杭州市余杭区人工智能研修班的通知"><body><p>培训对象：杭州市余杭区教师</p><p>本通知仅面向当地教师开展人工智能数字化教学培训。本页面为离线测试样例，不是实际课程，不可据此报名。费用、学时及截止日期未注明。</p></body></html>').encode()
        run,_=enqueue(source.id,user);execute_run(run.id,FakeClient(body));run_id=run.id
    result=client.get('/api/public/resources',headers=headers).json['data']
    assert result['total']==1 and result['items'][0]['applicable_region']=='other'
    assert not result['items'][0]['applicable']
    assert client.get('/api/public/resources?eligible=true',headers=headers).json['data']['total']==0
    assert client.get('/api/public/resources?teacher_id=999',headers=headers).status_code==404
    detail=client.get('/api/collection/runs/'+run_id,headers=headers).json['data']
    assert detail['report']['pages'][0]['raw_hash']
    for kind in ('statistics','resources'):
        response=client.get('/api/public/exports/'+kind,headers=headers)
        assert response.status_code==200 and response.data[:2]==b'PK'
