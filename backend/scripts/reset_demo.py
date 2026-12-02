"""仅用于本地SQLite演示库的显式重建；先备份，不允许含非演示教师的库。"""
import argparse
import shutil
from datetime import datetime
from pathlib import Path
from backend.app import create_app
from backend.app.extensions import db
from backend.app.models import Teacher
from backend.scripts.init_db import initialize

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--confirm-reset-demo",action="store_true")
    args=parser.parse_args()
    if not args.confirm_reset_demo: raise SystemExit("重建需显式指定 --confirm-reset-demo；当前未做任何修改")
    with create_app().app_context():
        if db.engine.dialect.name!="sqlite": raise SystemExit("仅支持本地SQLite演示库重建；MySQL请使用新建数据库初始化")
        if db.session.scalar(db.select(db.func.count()).select_from(Teacher).where(Teacher.demo.is_(False))):
            raise SystemExit("库中包含用户维护的教师，拒绝重建；请新建演示库")
        path=Path(db.engine.url.database)
        db.session.remove();db.engine.dispose()
        backup=path.with_suffix(".backup-"+datetime.now().strftime("%Y%m%d%H%M%S")+".db")
        if path.exists(): shutil.copy2(path,backup)
        db.drop_all()
        print(initialize(demo=True))
        print("重建前备份：",backup)
