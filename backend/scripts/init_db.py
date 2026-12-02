import argparse
from backend.app import create_app
from backend.app.extensions import db
from backend.app.models import SystemSetting
from backend.config import DEFAULT_SETTINGS

def initialize(demo=False):
    db.create_all()
    if not db.session.get(SystemSetting, 1):
        db.session.add(SystemSetting(id=1, payload=dict(DEFAULT_SETTINGS)))
        db.session.commit()
    from backend.app.collection.sources import initialize_sources
    initialize_sources()
    if demo:
        from backend.scripts.seed_demo import seed_demo
        return seed_demo()
    return {"message": "数据库结构已初始化；未创建演示账号"}

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo", action="store_true")
    args = parser.parse_args()
    with create_app().app_context():
        print(initialize(args.demo))
