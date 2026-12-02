import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

class Config:
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL", "sqlite:///" + str(ROOT / "data" / "teacher_portrait.db"))
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SECRET_KEY = os.getenv("SECRET_KEY") or os.urandom(32).hex()
    MAX_CONTENT_LENGTH = 20 * 1024 * 1024
    JSON_AS_ASCII = False
    CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
    TESTING = False

DEFAULT_SETTINGS = {
    "weights": [0.30, 0.25, 0.25, 0.20],
    "thresholds": [85, 70, 60],
    "monthly_usage_target": 20,
    "training_hours_target": 24,
    "recommendation_weights": [0.40, 0.25, 0.15, 0.10, 0.10],
    "version": 1,
    "data_version": 1,
}
DIMENSIONS = ["AI场景覆盖度", "工具使用频率", "教学能力自评", "培训参与度"]
SCENES = ["智能备课", "课堂教学", "作业批改", "学习评价", "资源生成", "在线教研"]
