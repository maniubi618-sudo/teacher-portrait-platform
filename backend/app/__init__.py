from pathlib import Path
from flask import Flask, jsonify, request
from flask_cors import CORS
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.exceptions import HTTPException
from backend.config import Config
from .extensions import db
from .utils.responses import ApiError

def create_app(config=None):
    app = Flask(__name__, instance_path=str(Path(__file__).resolve().parents[2] / "data"))
    app.config.from_object(Config)
    if config:
        app.config.update(config)
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    app.json.ensure_ascii = False
    CORS(app, resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}})
    db.init_app(app)
    from . import models
    from .api.auth import bp
    app.register_blueprint(bp)
    # 业务蓝图在后续阶段接入，应用工厂也可用于独立测试。
    try:
        from .api.routes import bp as business
        app.register_blueprint(business)
    except ModuleNotFoundError as exc:
        if exc.name != "backend.app.api.routes":
            raise

    from .api.collection import bp as collection_bp
    app.register_blueprint(collection_bp)

    @app.before_request
    def validate_json_object():
        if request.method in ("POST","PUT","PATCH") and request.is_json and not isinstance(request.get_json(silent=True),dict):
            raise ApiError("请求JSON必须为对象")

    @app.get("/api/health")
    def health():
        db.session.execute(db.text("SELECT 1"))
        return jsonify(success=True, data={"status": "ok", "service": "教师画像平台"}, error=None, meta={})

    @app.errorhandler(ApiError)
    def api_error(exc):
        db.session.rollback()
        return jsonify(success=False, data=None, error={"code": exc.code, "message": exc.message}, meta={}), exc.status

    @app.errorhandler(HTTPException)
    def http_error(exc):
        return jsonify(success=False, data=None, error={"code": exc.code, "message": "文件超过20MB限制" if exc.code == 413 else str(exc.description)}, meta={}), exc.code

    @app.errorhandler(SQLAlchemyError)
    def database_error(exc):
        db.session.rollback()
        app.logger.exception("数据库操作失败")
        return jsonify(success=False, data=None, error={"code": "database_error", "message": "数据库操作失败，请检查连接、表结构和初始化状态"}, meta={}), 503

    @app.errorhandler(Exception)
    def unexpected_error(exc):
        db.session.rollback()
        app.logger.exception("未处理异常")
        return jsonify(success=False, data=None, error={"code": "server_error", "message": "服务处理失败，请查看后端日志"}, meta={}), 500

    return app
