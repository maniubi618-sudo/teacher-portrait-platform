from backend.app import create_app
from backend.app.collection.sources import initialize_sources
if __name__=="__main__":
    with create_app().app_context():
        print("公开来源增量初始化完成，新增来源：",initialize_sources())
