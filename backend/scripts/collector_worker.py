"""单机独立采集服务；Flask应用工厂不创建任何调度线程。"""
import os
import signal
import time
from apscheduler.schedulers.background import BackgroundScheduler
from filelock import FileLock,Timeout
from backend.app import create_app
from backend.app.extensions import db
from backend.app.models import CollectorRuntime,CollectionRun,utcnow
from backend.app.collection.sources import initialize_sources
from backend.app.collection.pipeline import execute_run,recover_interrupted,runtime_heartbeat
from backend.app.collection.scheduling import tick_schedules
from backend.config import ROOT

def start_runtime():
    row=db.session.get(CollectorRuntime,1)
    if not row:
        row=CollectorRuntime(id=1,state="idle");db.session.add(row)
    row.pid=os.getpid();row.state="idle";row.heartbeat_at=utcnow();db.session.commit()

def run_worker(once_ids=None):
    app=create_app()
    lock=FileLock(str(ROOT/"data"/"collector.lock"))
    try:lock.acquire(timeout=0)
    except Timeout:
        print("采集服务已在运行；新任务保留在队列中，由现有服务处理。",flush=True)
        return False
    scheduler=None
    try:
        with app.app_context():
            initialize_sources();start_runtime();recovered=recover_interrupted()
            print("公开采集服务已启动；异常中断恢复记录："+str(recovered),flush=True)
        if once_ids is not None:
            for run_id in once_ids:
                with app.app_context():
                    execute_run(run_id)
                    row=db.session.get(CollectionRun,run_id)
                    print(row.id,row.source_id,row.status,row.report.get("new"),row.report.get("failed"),flush=True)
            return True
        def tick():
            with app.app_context():
                row=db.session.get(CollectorRuntime,1)
                if row:row.heartbeat_at=utcnow();db.session.commit()
                tick_schedules()
        scheduler=BackgroundScheduler(timezone="Asia/Shanghai",job_defaults={"coalesce":True,"max_instances":1})
        scheduler.add_job(tick,"interval",seconds=10,id="schedule_tick",next_run_time=None)
        scheduler.start()
        # 立刻执行一次恢复与到期判断，然后启用周期任务。
        tick();scheduler.resume_job("schedule_tick")
        while True:
            with app.app_context():
                row=db.session.scalar(db.select(CollectionRun).where(CollectionRun.status=="queued").order_by(CollectionRun.created_at).limit(1))
                if row:execute_run(row.id)
                else:runtime_heartbeat("idle")
            time.sleep(1)
    except (KeyboardInterrupt,SystemExit):
        print("采集服务正在退出",flush=True)
    finally:
        if scheduler:scheduler.shutdown(wait=False)
        with app.app_context():
            recover_interrupted()
            row=db.session.get(CollectorRuntime,1)
            if row:row.state="stopped";row.heartbeat_at=utcnow();db.session.commit()
        lock.release()

if __name__=="__main__":
    def terminate(*_):raise SystemExit
    signal.signal(signal.SIGTERM,terminate)
    run_worker()
