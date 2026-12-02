import os
import hashlib
from datetime import date
from calendar import monthrange
import numpy as np
from werkzeug.security import generate_password_hash
from backend.app import create_app
from backend.app.extensions import db
from backend.app.models import (Region, School, Subject, Teacher, User, Observation, ToolUsage,
    AIScene, Questionnaire, Training, Measure, ImportBatch, RawRecord)
from backend.app.services.data import ensure_month, development_stage, bump_data_version, STAGES
from backend.app.etl.cleaning import clean_monthly

# 行政区真实名称仅作为维度；学校、教师及业务记录全部虚构。
REGIONS = [
 ("460000","海南省",[("460100","海口市",[("460106","龙华区"),("460108","美兰区")]),("460200","三亚市",[("460202","海棠区"),("460203","吉阳区")])]),
 ("440000","广东省",[("440100","广州市",[("440106","天河区"),("440104","越秀区")]),("440300","深圳市",[("440305","南山区"),("440304","福田区")])]),
 ("330000","浙江省",[("330100","杭州市",[("330106","西湖区"),("330105","拱墅区")]),("330200","宁波市",[("330203","海曙区"),("330212","鄞州区")])]),
 ("420000","湖北省",[("420100","武汉市",[("420106","武昌区"),("420111","洪山区")]),("420500","宜昌市",[("420502","西陵区"),("420503","伍家岗区")])]),
]
RESOURCE_ROWS = [
 ("AI辅助备课培训",0,6,2,"AI教学工具、学科课程标准","完成一个可复用的AI辅助备课方案",0.70),
 ("智能批改工具应用",0,4,2,"脱敏练习样例、批改工具","在作业批改中增加一种经过人工复核的AI应用",0.65),
 ("数字化课堂教学实践",1,8,3,"交互教学平台、课堂设备","连续两周记录有效课堂工具使用",0.75),
 ("数字资源开发",1,6,3,"资源编辑工具、开放授权素材","开发并实际使用一个学科数字资源包",0.65),
 ("数字化教学设计培训",2,8,2,"教学设计模板、同伴反馈","完成设计、实施、评价的一体化方案",0.70),
 ("数据驱动教学反思",2,4,3,"匿名学习数据、反思记录表","完成一次有数据依据的教学反思并复测",0.60),
 ("教师在线教研",3,6,1,"在线教研平台、校内同伴","完成一次主题教研与学习总结",0.60),
 ("数字化教学评价",3,8,3,"评价量规、培训课程","完成数字评价培训并通过课程考核",0.75),
]

def seed_demo(seed=42):
    if db.session.scalar(db.select(Teacher).where(Teacher.demo.is_(True)).limit(1)):
        return {"status":"skipped","message":"演示数据已存在；未覆盖任何记录"}
    rng = np.random.default_rng(seed)
    districts = []
    for pid,pname,cities in REGIONS:
        db.session.add(Region(id=pid,name=pname,level="province")); db.session.flush()
        for cid,cname,children in cities:
            db.session.add(Region(id=cid,name=cname,level="city",parent_id=pid)); db.session.flush()
            for did,dname in children:
                db.session.add(Region(id=did,name=dname,level="district",parent_id=cid))
                districts.append((did,dname))
    db.session.flush()
    for i in range(24):
        did,dname = districts[i % len(districts)]
        db.session.add(School(id=i+1,name=f"演示·{dname}数智{i+1:02d}中学（虚构）",region_id=did,demo=True))
    subjects = ["语文","数学","英语","物理","历史","地理","信息科技","体育"]
    for i,name in enumerate(subjects,1): db.session.add(Subject(id=i,name=name))
    for i,(title,dim,hours,difficulty,resources,goal,benefit) in enumerate(RESOURCE_ROWS,1):
        db.session.add(Measure(id=i,title=title,dimension=dim,stages=STAGES if i%3 else STAGES[1:],
            subjects=[],hours=hours,difficulty=difficulty,resources=resources,goal=goal,expected_benefit=benefit))
    db.session.flush()
    months=[ensure_month(date(2026,m,1)) for m in range(5,11)]
    teachers, abilities = [], []
    school_effect = rng.normal(0,0.35,24)
    for i in range(1,501):
        school_id = (i-1)%24+1
        years = int(np.clip(rng.gamma(2.4,4.5),0,38))
        subject_id = int(rng.integers(1,9))
        grade = str(int(rng.choice([8,9] if subject_id==4 else [7,8] if subject_id==6 else [7,8,9]))) + "年级"
        teacher=Teacher(id=i,code=f"DEMO{i:04d}",name=f"演示教师{i:04d}",school_id=school_id,
            subject_id=subject_id,grade=grade,teaching_years=years,stage=development_stage(years),demo=True)
        db.session.add(teacher); teachers.append(teacher)
        abilities.append(float(rng.normal(0,0.8)+school_effect[school_id-1]+(0.35 if subject_id==7 else 0)-0.012*(years-12)))
    db.session.flush()
    users=[("admin","全局演示管理员","admin",None,None,None),
           ("school_admin","校级管理员","admin",1,None,None),
           ("researcher","海南教研员","researcher",None,"460000",None),
           ("teacher","我的教师工作台","teacher",None,None,1),
           ("authority","海南教育主管部门","authority",None,"460000",None)]
    password=os.getenv("DEMO_PASSWORD","Demo@2026")
    for username,name,role,school,region,tid in users:
        if not db.session.scalar(db.select(User).where(User.username==username)):
            db.session.add(User(username=username,display_name=name,role=role,school_id=school,region_id=region,
                teacher_id=tid,password_hash=generate_password_hash(password,method="scrypt")))
    batch_id = hashlib.md5(("demo-"+str(seed)).encode()).hexdigest()
    batch=ImportBatch(id=batch_id,filename="fixed_seed_demo_monthly.json",file_hash=hashlib.sha256(str(seed).encode()).hexdigest(),
        kind="demo_monthly",scope_key="demo",status="committed",report={})
    db.session.add(batch); db.session.flush()
    total_issues, affected, duplicated, raw_number = 0,0,0,0
    seen=set()
    for teacher,ability in zip(teachers,abilities):
        for mi,month in enumerate(months):
            strength = 1/(1+np.exp(-(ability+mi*.11+rng.normal(0,.20))))
            tool_count=int(rng.poisson(3+strength*35))
            covered=rng.random(6) < np.clip(strength*.8+mi*.025,.08,.92)
            scenes=[int(rng.poisson(2+strength*9)) if flag else 0 for flag in covered]
            answers=np.clip(np.rint(rng.normal(1.5+strength*3.2,.55,8)),1,5).astype(int).tolist()
            measure=int(rng.integers(1,9))
            enrolled=bool(rng.random()<.35+strength*.25)
            completed=bool(enrolled and rng.random()<.55+strength*.35)
            hours=round(float(rng.uniform(3,9)),1) if enrolled else 0
            payload={"teacher_id":teacher.id,"month":month.isoformat(),"tool_count":tool_count,
                "scenes":scenes,"answers":answers,"measure_id":measure,"hours":hours,"completed":completed,
                "enrolled":enrolled,"exam_score":round(float(np.clip(rng.normal(55+strength*35,8),0,100)),1) if completed else None}
            dirty=rng.random()
            if dirty<.014: payload["tool_count"]=None
            elif dirty<.025: payload["tool_count"]=-20
            elif dirty<.040: payload["tool_count"]=str(tool_count)
            if rng.random()<.025: payload["answers"]=None
            if rng.random()<.012: payload["scenes"]=None
            if completed and rng.random()<.018: payload["exam_score"]=190
            for copy in range(2 if rng.random()<.008 else 1):
                raw_number+=1; cleaned,issues=clean_monthly(payload)
                key=(teacher.id,month)
                if key in seen:
                    duplicated+=1
                    db.session.add(RawRecord(batch_id=batch_id,row_number=raw_number,payload=payload,cleaned=None,
                        issues=[{"field":"teacher/month","reason":"重复记录已跳过"}],state="duplicate"))
                    continue
                seen.add(key); total_issues+=len(issues); affected+=bool(issues)
                db.session.add(RawRecord(batch_id=batch_id,row_number=raw_number,payload=payload,cleaned=cleaned,issues=issues,state="repaired" if issues else "accepted"))
                training_ok=cleaned["hours"] is not None and (not completed or cleaned["exam_score"] is not None)
                db.session.add(Observation(teacher_id=teacher.id,month_id=month,tools_observed=cleaned["tool_count"] is not None,
                    scenes_observed=cleaned["scenes"] is not None,training_observed=training_ok))
                if cleaned["tool_count"] is not None:
                    counts=rng.multinomial(cleaned["tool_count"],[.28,.34,.16,.22])
                    for source,count in zip(["smart_grading","smart_classroom","online_research","resource_log"],counts):
                        db.session.add(ToolUsage(teacher_id=teacher.id,month_id=month,source=source,count=int(count)))
                if cleaned["scenes"] is not None:
                    for scene,count in enumerate(cleaned["scenes"]):
                        db.session.add(AIScene(teacher_id=teacher.id,month_id=month,scene=scene,count=count))
                if cleaned["answers"] is not None:
                    db.session.add(Questionnaire(teacher_id=teacher.id,month_id=month,assessment_date=month.replace(day=monthrange(month.year,month.month)[1]),
                        answers=cleaned["answers"],source_key=f"demo-{seed}-{teacher.id}-{month}"))
                if enrolled and training_ok:
                    db.session.add(Training(teacher_id=teacher.id,month_id=month,measure_id=measure,hours=cleaned["hours"],completed=completed,exam_score=cleaned["exam_score"]))
    batch.report={"total":raw_number,"accepted":3000,"affected_rows":affected,"issues":total_issues,"duplicates":duplicated,
        "demo":True,"seed":seed,"period":["2026-05","2026-10"],"message":"非法字段保留缺失状态；重复行跳过；所有实体与行为数据均为模拟"}
    bump_data_version()
    db.session.commit()
    return {"status":"created","teachers":500,"schools":24,"quality":batch.report}

if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(); parser.add_argument("--seed",type=int,default=42); args=parser.parse_args()
    from backend.scripts.init_db import initialize
    with create_app().app_context():
        initialize(); print(seed_demo(args.seed))
