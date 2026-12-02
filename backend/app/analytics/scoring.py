import numpy as np
from collections import defaultdict
from ..extensions import db
from ..models import Observation, ToolUsage, AIScene, Questionnaire, Training
from ..services.data import parse_period, teacher_rows

def score_features(scene_count, usage_count, answers, trainings, observed, months, config):
    """A=场景覆盖/6；F=次数/目标；Q=(Likert均值-1)/4；T=培训三项加权。"""
    features=[None,None,None,None]
    if observed[0]: features[0]=min(100.0,scene_count/6*100)
    if observed[1]: features[1]=min(100.0,usage_count/(config["monthly_usage_target"]*months)*100)
    if answers: features[2]=(float(np.mean(answers))-1)/4*100
    if observed[2]:
        if not trainings: features[3]=0.0
        elif any(t.completed and t.exam_score is None for t in trainings): features[3]=None
        else:
            hours=sum(t.hours for t in trainings)
            complete=sum(bool(t.completed) for t in trainings)/len(trainings)
            exams=[t.exam_score for t in trainings if t.completed and t.exam_score is not None]
            quality=float(np.mean(exams))/100 if exams else 0
            # 未完成课程不计考核贡献；完成课程缺失考核则为未知。
            features[3]=100*(.5*min(hours/(config["training_hours_target"]*months/6),1)+.3*complete+.2*quality)
    features=[round(float(x),3) if x is not None else None for x in features]
    score=round(float(np.dot(features,config["weights"])),3) if all(x is not None for x in features) else None
    thresholds=config["thresholds"]
    level="数据待补齐" if score is None else "优秀" if score>=thresholds[0] else "良好" if score>=thresholds[1] else "基础" if score>=thresholds[2] else "待提升"
    return features,score,level

def build_scores(teachers, params, config, anonymize=False):
    rows=teacher_rows(teachers,anonymize)
    if not rows: return []
    ids=[r["id"] for r in rows]
    start,end,months=parse_period(params)
    def records(model):
        return db.session.scalars(db.select(model).where(model.teacher_id.in_(ids),model.month_id>=start,model.month_id<=end))
    observations=defaultdict(dict); tools=defaultdict(int); scenes=defaultdict(set); surveys={}; training=defaultdict(list)
    for x in records(Observation): observations[x.teacher_id][x.month_id]=x
    for x in records(ToolUsage): tools[x.teacher_id]+=x.count
    for x in records(AIScene):
        if x.count>0: scenes[x.teacher_id].add(x.scene)
    for x in records(Questionnaire):
        prev=surveys.get(x.teacher_id)
        if not prev or (x.assessment_date,x.submitted_at,x.id)>(prev.assessment_date,prev.submitted_at,prev.id): surveys[x.teacher_id]=x
    for x in records(Training): training[x.teacher_id].append(x)
    for row in rows:
        tid=row["id"]; obs=observations[tid]
        flags=[all(month in obs and getattr(obs[month],field) for month in months) for field in ("scenes_observed","tools_observed","training_observed")]
        questionnaire=surveys.get(tid)
        features,score,level=score_features(len(scenes[tid]),tools[tid],questionnaire.answers if questionnaire else None,training[tid],flags,len(months),config)
        row.update(features=features,score=score,level=level,ai_used=bool(scenes[tid]),trained=bool(training[tid]),
            usage_count=tools[tid],training_hours=round(sum(x.hours for x in training[tid]),1),
            evidence={"period":[str(start),str(end)],"months":len(months),"observed":flags,"scene_count":len(scenes[tid]),
                "usage_count":tools[tid],"survey_id":questionnaire.id if questionnaire else None,
                "survey_mean":round(float(np.mean(questionnaire.answers)),3) if questionnaire else None,
                "usage_target":config["monthly_usage_target"]*len(months),"training_target":config["training_hours_target"]*len(months)/6,
                "weights":config["weights"],
                "survey_date":str(questionnaire.assessment_date) if questionnaire else None,"training_records":len(training[tid]),
                "sources":["AI场景月度记录","四类工具日志","8题自评问卷","培训记录"]})
    return rows

def mean(values):
    values=[float(x) for x in values if x is not None and np.isfinite(x)]
    return round(float(np.mean(values)),3) if values else None
