"""可重复运行的分析管线；事实导入后按给定月度窗口重建可追溯快照。"""
import argparse
from backend.app import create_app
from backend.app.extensions import db
from backend.app.models import User
from backend.app.services.data import scoped_query, settings
from backend.app.analytics.scoring import build_scores
from backend.app.services.analysis import analysis_snapshot

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--username",default="admin")
    parser.add_argument("--start",default="2026-05")
    parser.add_argument("--end",default="2026-10")
    args=parser.parse_args()
    with create_app().app_context():
        user=db.session.scalar(db.select(User).where(User.username==args.username,User.active.is_(True)))
        if not user: raise SystemExit("账号不存在；请先初始化或指定已有账号")
        params={"start_date":args.start,"end_date":args.end}
        teachers=list(db.session.scalars(scoped_query(user,params,reference=user.role=="teacher")))
        rows=build_scores(teachers,params,settings(),user.role!="admin")
        snapshot,run_id=analysis_snapshot(rows,params,user)
        print({"run_id":run_id,"sample_size":len(rows),"complete_count":snapshot["complete_count"],
            "cluster":snapshot["cluster"].get("k"),"entropy_status":snapshot["entropy"]["status"]})
