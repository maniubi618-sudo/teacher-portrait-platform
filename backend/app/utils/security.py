import hashlib
from functools import wraps
from flask import request, g
from ..extensions import db
from ..models import AuthSession, User, utcnow
from .responses import ApiError

def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()

def authenticated(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        header = request.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            raise ApiError("请先登录", 401, "unauthorized")
        session = db.session.get(AuthSession, token_hash(header[7:]))
        if not session or session.expires_at <= utcnow():
            raise ApiError("登录已过期，请重新登录", 401, "unauthorized")
        user = db.session.get(User, session.user_id)
        if not user or not user.active:
            raise ApiError("账号不可用", 401)
        g.user, g.auth_session = user, session
        return fn(*args, **kwargs)
    return wrapped

def require_roles(*roles):
    if g.user.role not in roles:
        raise ApiError("当前角色无权执行此操作", 403, "forbidden")

def user_dict(user):
    return {key: getattr(user, key) for key in ("id", "username", "display_name", "role", "school_id", "region_id", "teacher_id")}
