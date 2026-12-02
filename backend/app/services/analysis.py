import hashlib
import json
from sqlalchemy.exc import IntegrityError
from collections import defaultdict
from ..extensions import db
from ..models import AnalysisRun, Evaluation, PortraitResult, IndexResult
from ..analytics.models import cluster_teachers, entropy_index, correlations, regress_future
from ..analytics.scoring import build_scores
from .data import settings, parse_period, scoped_query

def analysis_snapshot(rows, params, user):
    config=settings()
    period=parse_period(params)[:2]
    key=hashlib.sha256(json.dumps({"ids":[r["id"] for r in rows],"period":[str(x) for x in period],
        "data":config["data_version"],"method":config["version"],"user":user.id},sort_keys=True).encode()).hexdigest()
    existing=db.session.scalar(db.select(AnalysisRun).where(AnalysisRun.cache_key==key))
    if existing:
        return existing.summary,existing.id
    eligible=[r for r in rows if all(x is not None for x in r["features"])]
    matrix=[r["features"] for r in eligible]
    cluster=cluster_teachers(matrix)
    entropy=entropy_index(matrix)
    labels=cluster.pop("labels",[])
    scores=entropy.pop("scores",[])
    group_map={group["id"]:group for group in cluster.get("groups",[])}
    membership={str(row["id"]):{"id":label,"name":group_map[label]["name"]} for row,label in zip(eligible,labels)}
    indices={str(row["id"]):round(score,4) for row,score in zip(eligible,scores)}
    summary={"cluster":cluster,"entropy":entropy,"membership":membership,"indices":indices,
        "sample_size":len(rows),"complete_count":len(eligible),"excluded_count":len(rows)-len(eligible)}
    run=AnalysisRun(cache_key=key,data_version=config["data_version"],method_version=config["version"],
        scope_key="user:"+str(user.id),parameters={"period":[str(x) for x in period],"teacher_ids":[r["id"] for r in rows]},summary=summary)
    try:
        db.session.add(run); db.session.flush()
    except IntegrityError:
        db.session.rollback()
        concurrent=db.session.scalar(db.select(AnalysisRun).where(AnalysisRun.cache_key==key))
        if concurrent: return concurrent.summary,concurrent.id
        raise
    for row in rows:
        db.session.add(Evaluation(teacher_id=row["id"],run_id=run.id,features=row["features"],score=row["score"],level=row["level"],evidence=row["evidence"]))
    for row,label in zip(eligible,labels):
        db.session.add(PortraitResult(teacher_id=row["id"],run_id=run.id,cluster_id=label,label=group_map[label]["name"]))
    for row,value in zip(eligible,scores):
        db.session.add(IndexResult(teacher_id=row["id"],run_id=run.id,value=value))
    db.session.commit()
    return summary,run.id

def reference_rows(user,params):
    # 教师的模型参照限定在本人学校；调用方只返回匿名汇总和本人结果。
    teachers=list(db.session.scalars(scoped_query(user,params,reference=user.role=="teacher")))
    return build_scores(teachers,params,settings(),anonymize=user.role!="admin")

def regression_data(teachers,params):
    months=parse_period(params)[2]
    if len(months)<2: return {"status":"unavailable","reason":"回归需要至少两个月的观测窗口","sample_size":0}
    monthly=[]
    for month in months:
        monthly.append({r["id"]:r for r in build_scores(teachers,{"start_date":str(month),"end_date":str(month)},settings())})
    records=[]
    for teacher in teachers:
        for i in range(len(monthly)-1,0,-1):
            previous,current=monthly[i-1][teacher.id],monthly[i][teacher.id]
            if all(v is not None for v in previous["features"]) and current["features"][1] is not None:
                records.append(previous["features"]+[teacher.teaching_years,current["features"][1]])
                break
    return regress_future(records)
