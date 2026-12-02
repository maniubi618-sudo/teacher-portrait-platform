import argparse
from backend.app import create_app
from backend.app.extensions import db
from backend.app.models import User
from backend.app.collection.sources import initialize_sources
from backend.app.collection.pipeline import enqueue
from backend.scripts.collector_worker import run_worker

if __name__=="__main__":
    parser=argparse.ArgumentParser(description="登记公开采集任务；--once在无常驻服务时直接执行本次任务")
    parser.add_argument("--sources",nargs="+",default=["moe_statistics","hainan_statistics","moe_policies","ncet_training"])
    parser.add_argument("--username",default="admin")
    parser.add_argument("--once",action="store_true")
    args=parser.parse_args()
    with create_app().app_context():
        initialize_sources()
        user=db.session.scalar(db.select(User).where(User.username==args.username))
        ids=[]
        for source in dict.fromkeys(args.sources):
            row,created=enqueue(source,user,"cli");ids.append(row.id)
            print("已排队",source,row.id,"新任务" if created else "复用同源在途任务",flush=True)
    if args.once:run_worker(ids)
    else:print("请保持 python -m backend.scripts.collector_worker 运行以消费队列。")
