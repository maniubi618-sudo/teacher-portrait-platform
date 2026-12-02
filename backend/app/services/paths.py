from ..extensions import db
from ..models import Measure, Training, Recommendation, TaskRecord
from ..services.data import settings
from backend.config import DIMENSIONS

PHASES=["学习与培训","教学实践","反思与复测"]

def generate_paths(teacher,row):
    config=settings()
    resources=list(db.session.scalars(db.select(Measure).order_by(Measure.id)))
    finished=set(db.session.scalars(db.select(Training.measure_id).where(Training.teacher_id==teacher.id,Training.completed.is_(True))))
    priorities=[]
    for measure in resources:
        score=row["features"][measure.dimension]
        if measure.id in finished or score is None: continue
        gap=max(85-score,0)/85
        match=1.0
        stage=1.0 if teacher.stage in measure.stages else 0.4
        subject=1.0 if not measure.subjects or row["subject"] in measure.subjects else .5
        feasibility=((5-measure.difficulty)/4+max(0,1-measure.hours/16))/2
        terms=[gap,match*subject,stage,measure.expected_benefit,feasibility]
        priority=round(100*sum(w*v for w,v in zip(config["recommendation_weights"],terms)),2)
        reason=f"{DIMENSIONS[measure.dimension]}为{score:.1f}分；目标85分，差距{max(85-score,0):.1f}分；适配{teacher.stage}，预计{measure.hours:g}学时。收益项为可配置规则假设。"
        priorities.append((priority,measure,reason))
    priorities.sort(key=lambda x:(-x[0],x[1].id))
    selected=priorities[:4]
    existing={r.measure_id:r for r in db.session.scalars(db.select(Recommendation).where(Recommendation.teacher_id==teacher.id))}
    for recommendation in existing.values(): recommendation.active=False
    paths=[]
    for priority,measure,reason in selected:
        recommendation=existing.get(measure.id)
        if not recommendation:
            recommendation=Recommendation(teacher_id=teacher.id,measure_id=measure.id,priority=priority,reason=reason,config_version=config["version"],active=True)
            db.session.add(recommendation); db.session.flush()
            for phase in range(3): db.session.add(TaskRecord(recommendation_id=recommendation.id,phase=phase,status="pending"))
            db.session.flush()
        recommendation.active=True; recommendation.priority=priority; recommendation.reason=reason; recommendation.config_version=config["version"]
        tasks=list(db.session.scalars(db.select(TaskRecord).where(TaskRecord.recommendation_id==recommendation.id).order_by(TaskRecord.phase)))
        paths.append({"id":recommendation.id,"measure_id":measure.id,"title":measure.title,"dimension":measure.dimension,"dimension_name":DIMENSIONS[measure.dimension],
            "hours":measure.hours,"difficulty":measure.difficulty,"resources":measure.resources,"goal":measure.goal,"priority":priority,
            "reason":reason,"expected_benefit":measure.expected_benefit,
            "tasks":[{"id":task.id,"phase":task.phase,"title":PHASES[task.phase],"status":task.status,"note":task.note,"updated_at":task.updated_at.isoformat()} for task in tasks]})
    db.session.commit()
    gaps=[{"dimension":DIMENSIONS[i],"score":score,"target":85,"gap":round(max(85-score,0),2) if score is not None else None} for i,score in enumerate(row["features"])]
    return {"teacher":row,"gaps":gaps,"paths":paths,"missing_dimensions":[DIMENSIONS[i] for i,v in enumerate(row["features"]) if v is None],
        "status":"needs_assessment" if any(v is None for v in row["features"]) else "advanced" if min(row["features"])>=85 else "ready",
        "note":"推荐优先级与预期收益属于规则评分，不代表已经验证的实际改善；完成任务不会自动增加能力分数。"}
