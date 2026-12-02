import pytest
from werkzeug.security import generate_password_hash
from backend.app import create_app
from backend.app.extensions import db
from backend.app.models import User, SystemSetting
from backend.config import DEFAULT_SETTINGS

@pytest.fixture
def app():
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite://", "SECRET_KEY": "test-only"})
    with app.app_context():
        db.create_all()
        db.session.add(SystemSetting(id=1, payload=dict(DEFAULT_SETTINGS)))
        db.session.add(User(username="admin", password_hash=generate_password_hash("test-password"), display_name="测试管理员", role="admin"))
        db.session.commit()
    yield app
    with app.app_context():
        db.session.remove()
        db.drop_all()

@pytest.fixture
def client(app):
    return app.test_client()

@pytest.fixture
def headers(client):
    result = client.post("/api/auth/login", json={"username":"admin","password":"test-password"})
    return {"Authorization": "Bearer " + result.json["data"]["token"]}
