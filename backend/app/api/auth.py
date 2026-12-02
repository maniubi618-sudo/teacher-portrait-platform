import secrets
from datetime import timedelta
from flask import Blueprint, request, g
from werkzeug.security import check_password_hash
from ..extensions import db
from ..models import User, AuthSession, utcnow
from ..utils.security import authenticated, token_hash, user_dict
from ..utils.responses import success, ApiError

bp = Blueprint("auth", __name__, url_prefix="/api/auth")

@bp.post("/login")
def login():
    body = request.get_json(silent=True) or {}
    user = db.session.scalar(db.select(User).where(User.username == body.get("username", "")))
    if not user or not user.active or not check_password_hash(user.password_hash, str(body.get("password", ""))):
        raise ApiError("用户名或密码错误", 401, "invalid_credentials")
    token = secrets.token_urlsafe(32)
    db.session.add(AuthSession(token_hash=token_hash(token), user_id=user.id, expires_at=utcnow() + timedelta(hours=8)))
    db.session.commit()
    return success({"token": token, "user": user_dict(user), "expires_in": 28800})

@bp.get("/me")
@authenticated
def me():
    return success(user_dict(g.user))

@bp.post("/logout")
@authenticated
def logout():
    db.session.delete(g.auth_session)
    db.session.commit()
    return success({"message": "已安全退出"})
