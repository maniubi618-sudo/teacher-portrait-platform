from collections import Counter, defaultdict
from ..analytics.scoring import build_scores, mean
from ..services.data import parse_period
from backend.config import DIMENSIONS

def group_scores(rows, key, id_key=None):
    groups=defaultdict(list)
    for r in rows: groups[r[key]].append(r)
    return [{"name":name,"id":values[0].get(id_key) if id_key else name,"count":len(values),
             "valid_count":sum(r["score"] is not None for r in values),"score":mean(r["score"] for r in values),
             "features":[mean(r["features"][i] for r in values) for i in range(4)]} for name,values in groups.items()]

def dashboard(rows, teachers, params, config):
    count=len(rows)
    valid=sum(r["score"] is not None for r in rows)
    scene_observed=[r for r in rows if r["evidence"]["observed"][0]]
    train_observed=[r for r in rows if r["evidence"]["observed"][2]]
    months=parse_period(params)[2]
    trend=[]
    for month in months:
        scores=build_scores(teachers,{"start_date":str(month),"end_date":str(month)},config)
        scene_rows=[r for r in scores if r["evidence"]["observed"][0]]
        trend.append({"month":month.strftime("%Y-%m"),"score":mean(r["score"] for r in scores),"valid_count":sum(r["score"] is not None for r in scores),
            "ai_rate":round(sum(r["ai_used"] for r in scene_rows)/len(scene_rows)*100,2) if scene_rows else None})
    changes={"score":None,"ai_rate":None}
    if len(trend)>1:
        for key in changes:
            if trend[-1][key] is not None and trend[-2][key] is not None:
                changes[key]=round(trend[-1][key]-trend[-2][key],2)
    return {"kpis":{"teachers":count,"average_score":mean(r["score"] for r in rows),
        "ai_rate":round(sum(r["ai_used"] for r in scene_observed)/len(scene_observed)*100,2) if scene_observed else None,
        "training_rate":round(sum(r["trained"] for r in train_observed)/len(train_observed)*100,2) if train_observed else None,
        "valid_count":valid,"coverage":round(valid/count*100,2) if count else 0,
        "ai_denominator":len(scene_observed),"training_denominator":len(train_observed)},
        "levels":[{"name":k,"value":v} for k,v in Counter(r["level"] for r in rows).items()],
        "subjects":[{"name":k,"value":v} for k,v in Counter(r["subject"] for r in rows).items()],
        "regions":group_scores(rows,"province","province_id"),"schools":sorted(group_scores(rows,"school","school_id"),key=lambda r:r["score"] if r["score"] is not None else -1,reverse=True),
        "trend":trend,"changes":changes,"dimensions":DIMENSIONS,"features":[mean(r["features"][i] for r in rows) for i in range(4)]}
