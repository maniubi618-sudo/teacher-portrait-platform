from datetime import datetime,timezone,timedelta
from zoneinfo import ZoneInfo
from apscheduler.triggers.cron import CronTrigger
from ..extensions import db
from ..models import CollectionSchedule,PublicSource,User,CollectorRuntime,utcnow
from ..utils.responses import ApiError
from .pipeline import enqueue,global_admin

TZ=ZoneInfo("Asia/Shanghai")
def next_due(config,after=None):
    after=after or datetime.now(timezone.utc)
    if after.tzinfo is None:after=after.replace(tzinfo=timezone.utc)
    trigger=CronTrigger(hour=config.hour,minute=config.minute,day_of_week=config.weekday if config.frequency=="weekly" else "*",timezone=TZ)
    due=trigger.get_next_fire_time(None,after+timedelta(seconds=1))
    return due.astimezone(timezone.utc).replace(tzinfo=None)

def validate_schedule(body):
    if type(body.get("enabled")) is not bool:raise ApiError("启用状态须为布尔值")
    if body.get("frequency") not in ("daily","weekly"):raise ApiError("仅支持每日或每周")
    values={}
    for key,high in [("hour",23),("minute",59),("weekday",6)]:
        value=body.get(key,0)
        if type(value) is not int or not 0<=value<=high:raise ApiError(key+"超出有效范围")
        values[key]=value
    return {**values,"frequency":body["frequency"],"enabled":body["enabled"],"timezone":"Asia/Shanghai"}

def tick_schedules(now=None):
    now=now or utcnow()
    schedules=list(db.session.scalars(db.select(CollectionSchedule).where(CollectionSchedule.enabled.is_(True),CollectionSchedule.next_run_at<=now)))
    for schedule in schedules:
        source=db.session.get(PublicSource,schedule.source_id);owner=db.session.get(User,schedule.owner_id)
        if not source.enabled or not global_admin(owner):
            schedule.enabled=False;db.session.commit();continue
        due=schedule.next_run_at
        # 长时间停机只创建一次补跑，不积压数十个相同来源任务。
        enqueue(source.id,owner,"scheduled","schedule:"+source.id+":"+due.isoformat())
        schedule.next_run_at=next_due(schedule,now);db.session.commit()
    return len(schedules)

def runtime_status():
    row=db.session.get(CollectorRuntime,1)
    online=bool(row and row.state!="stopped" and (utcnow()-row.heartbeat_at).total_seconds()<90)
    return {"online":online,"state":row.state if row else "not_started","pid":row.pid if row else None,
        "heartbeat_at":row.heartbeat_at.isoformat()+"Z" if row else None,"timezone":"Asia/Shanghai",
        "message":"采集服务在线" if online else "采集服务未运行或心跳超时；排队任务等待启动服务"}
