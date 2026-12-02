from datetime import datetime, timezone
from ..extensions import db

def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)

class Region(db.Model):
    __tablename__ = "dim_region"
    id = db.Column(db.String(12), primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    level = db.Column(db.String(16), nullable=False)
    parent_id = db.Column(db.String(12), db.ForeignKey("dim_region.id"), index=True)

class School(db.Model):
    __tablename__ = "dim_school"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False, unique=True)
    region_id = db.Column(db.String(12), db.ForeignKey("dim_region.id"), nullable=False, index=True)
    demo = db.Column(db.Boolean, default=True, nullable=False)

class Subject(db.Model):
    __tablename__ = "dim_subject"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(40), unique=True, nullable=False)

class Teacher(db.Model):
    __tablename__ = "dim_teacher"
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(40), unique=True, nullable=False)
    name = db.Column(db.String(80), nullable=False)
    school_id = db.Column(db.Integer, db.ForeignKey("dim_school.id"), nullable=False, index=True)
    subject_id = db.Column(db.Integer, db.ForeignKey("dim_subject.id"), nullable=False, index=True)
    grade = db.Column(db.String(20), nullable=False)
    teaching_years = db.Column(db.Integer, nullable=False)
    stage = db.Column(db.String(40), nullable=False)
    active = db.Column(db.Boolean, default=True, nullable=False)
    demo = db.Column(db.Boolean, default=False, nullable=False)
    __table_args__ = (db.CheckConstraint("teaching_years >= 0 AND teaching_years <= 50"),)

class User(db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(40), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    display_name = db.Column(db.String(80), nullable=False)
    role = db.Column(db.String(20), nullable=False)
    school_id = db.Column(db.Integer, db.ForeignKey("dim_school.id"))
    region_id = db.Column(db.String(12), db.ForeignKey("dim_region.id"))
    teacher_id = db.Column(db.Integer, db.ForeignKey("dim_teacher.id"))
    active = db.Column(db.Boolean, default=True, nullable=False)
    __table_args__ = (db.CheckConstraint("role IN ('admin','researcher','teacher','authority')"),)

class AuthSession(db.Model):
    __tablename__ = "auth_sessions"
    token_hash = db.Column(db.String(64), primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    expires_at = db.Column(db.DateTime, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

class SystemSetting(db.Model):
    __tablename__ = "system_settings"
    id = db.Column(db.Integer, primary_key=True, default=1)
    payload = db.Column(db.JSON, nullable=False)

class TimeDimension(db.Model):
    __tablename__ = "dim_time"
    id = db.Column(db.Date, primary_key=True)
    year = db.Column(db.Integer, nullable=False)
    month = db.Column(db.Integer, nullable=False)
    label = db.Column(db.String(7), unique=True, nullable=False)

class Observation(db.Model):
    """记录数据源是否完整观测，区分未采集与确认无活动。"""
    __tablename__ = "source_observations"
    id = db.Column(db.Integer, primary_key=True)
    teacher_id = db.Column(db.Integer, db.ForeignKey("dim_teacher.id"), nullable=False, index=True)
    month_id = db.Column(db.Date, db.ForeignKey("dim_time.id"), nullable=False, index=True)
    tools_observed = db.Column(db.Boolean, nullable=False, default=False)
    scenes_observed = db.Column(db.Boolean, nullable=False, default=False)
    training_observed = db.Column(db.Boolean, nullable=False, default=False)
    __table_args__ = (db.UniqueConstraint("teacher_id", "month_id"),)

class ToolUsage(db.Model):
    __tablename__ = "fact_tool_usage"
    id = db.Column(db.Integer, primary_key=True)
    teacher_id = db.Column(db.Integer, db.ForeignKey("dim_teacher.id"), nullable=False, index=True)
    month_id = db.Column(db.Date, db.ForeignKey("dim_time.id"), nullable=False, index=True)
    source = db.Column(db.String(40), nullable=False)
    count = db.Column(db.Integer, nullable=False)
    __table_args__ = (db.UniqueConstraint("teacher_id", "month_id", "source"), db.CheckConstraint("count >= 0"))

class AIScene(db.Model):
    __tablename__ = "fact_ai_scene"
    id = db.Column(db.Integer, primary_key=True)
    teacher_id = db.Column(db.Integer, db.ForeignKey("dim_teacher.id"), nullable=False, index=True)
    month_id = db.Column(db.Date, db.ForeignKey("dim_time.id"), nullable=False, index=True)
    scene = db.Column(db.Integer, nullable=False)
    count = db.Column(db.Integer, nullable=False)
    __table_args__ = (db.UniqueConstraint("teacher_id", "month_id", "scene"), db.CheckConstraint("count >= 0"), db.CheckConstraint("scene >= 0 AND scene < 6"))

class Questionnaire(db.Model):
    __tablename__ = "fact_questionnaire"
    id = db.Column(db.Integer, primary_key=True)
    teacher_id = db.Column(db.Integer, db.ForeignKey("dim_teacher.id"), nullable=False, index=True)
    month_id = db.Column(db.Date, db.ForeignKey("dim_time.id"), nullable=False, index=True)
    assessment_date = db.Column(db.Date, nullable=False, index=True)
    answers = db.Column(db.JSON, nullable=False)
    submitted_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    source_key = db.Column(db.String(100), nullable=False, unique=True)

class Measure(db.Model):
    __tablename__ = "improvement_measures"
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(120), nullable=False)
    dimension = db.Column(db.Integer, nullable=False)
    stages = db.Column(db.JSON, nullable=False)
    subjects = db.Column(db.JSON, nullable=False)
    hours = db.Column(db.Float, nullable=False)
    difficulty = db.Column(db.Integer, nullable=False)
    resources = db.Column(db.String(300), nullable=False)
    goal = db.Column(db.String(300), nullable=False)
    expected_benefit = db.Column(db.Float, nullable=False)

class Training(db.Model):
    __tablename__ = "fact_training"
    id = db.Column(db.Integer, primary_key=True)
    teacher_id = db.Column(db.Integer, db.ForeignKey("dim_teacher.id"), nullable=False, index=True)
    month_id = db.Column(db.Date, db.ForeignKey("dim_time.id"), nullable=False, index=True)
    measure_id = db.Column(db.Integer, db.ForeignKey("improvement_measures.id"), nullable=False)
    hours = db.Column(db.Float, nullable=False)
    completed = db.Column(db.Boolean, nullable=False)
    exam_score = db.Column(db.Float)
    __table_args__ = (db.UniqueConstraint("teacher_id", "month_id", "measure_id"), db.CheckConstraint("hours >= 0"), db.CheckConstraint("exam_score IS NULL OR (exam_score >= 0 AND exam_score <= 100)"))

class ImportBatch(db.Model):
    __tablename__ = "import_batches"
    id = db.Column(db.String(32), primary_key=True)
    filename = db.Column(db.String(255), nullable=False)
    file_hash = db.Column(db.String(64), nullable=False)
    kind = db.Column(db.String(40), nullable=False)
    scope_key = db.Column(db.String(80), nullable=False)
    uploader_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    status = db.Column(db.String(20), nullable=False, default="preview")
    report = db.Column(db.JSON, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    __table_args__ = (db.UniqueConstraint("file_hash", "kind", "scope_key"),)

class RawRecord(db.Model):
    __tablename__ = "ods_raw_records"
    id = db.Column(db.Integer, primary_key=True)
    batch_id = db.Column(db.String(32), db.ForeignKey("import_batches.id"), nullable=False, index=True)
    row_number = db.Column(db.Integer, nullable=False)
    payload = db.Column(db.JSON, nullable=False)
    cleaned = db.Column(db.JSON)
    issues = db.Column(db.JSON, nullable=False)
    state = db.Column(db.String(20), nullable=False)
    __table_args__ = (db.UniqueConstraint("batch_id", "row_number"),)

class AnalysisRun(db.Model):
    __tablename__ = "analysis_runs"
    id = db.Column(db.Integer, primary_key=True)
    cache_key = db.Column(db.String(64), unique=True, nullable=False)
    data_version = db.Column(db.Integer, nullable=False)
    method_version = db.Column(db.Integer, nullable=False)
    scope_key = db.Column(db.String(80), nullable=False)
    parameters = db.Column(db.JSON, nullable=False)
    summary = db.Column(db.JSON, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

class Evaluation(db.Model):
    __tablename__ = "dws_evaluations"
    id = db.Column(db.Integer, primary_key=True)
    teacher_id = db.Column(db.Integer, db.ForeignKey("dim_teacher.id"), nullable=False, index=True)
    run_id = db.Column(db.Integer, db.ForeignKey("analysis_runs.id"), nullable=False, index=True)
    features = db.Column(db.JSON, nullable=False)
    score = db.Column(db.Float)
    level = db.Column(db.String(20), nullable=False)
    evidence = db.Column(db.JSON, nullable=False)
    __table_args__ = (db.UniqueConstraint("teacher_id", "run_id"),)

class PortraitResult(db.Model):
    __tablename__ = "dws_portraits"
    id = db.Column(db.Integer, primary_key=True)
    teacher_id = db.Column(db.Integer, db.ForeignKey("dim_teacher.id"), nullable=False, index=True)
    run_id = db.Column(db.Integer, db.ForeignKey("analysis_runs.id"), nullable=False)
    cluster_id = db.Column(db.Integer, nullable=False)
    label = db.Column(db.String(100), nullable=False)
    __table_args__ = (db.UniqueConstraint("teacher_id", "run_id"),)

class IndexResult(db.Model):
    __tablename__ = "dws_development_indices"
    id = db.Column(db.Integer, primary_key=True)
    teacher_id = db.Column(db.Integer, db.ForeignKey("dim_teacher.id"), nullable=False, index=True)
    run_id = db.Column(db.Integer, db.ForeignKey("analysis_runs.id"), nullable=False)
    value = db.Column(db.Float, nullable=False)
    __table_args__ = (db.UniqueConstraint("teacher_id", "run_id"),)

class Recommendation(db.Model):
    __tablename__ = "path_recommendations"
    id = db.Column(db.Integer, primary_key=True)
    teacher_id = db.Column(db.Integer, db.ForeignKey("dim_teacher.id"), nullable=False, index=True)
    measure_id = db.Column(db.Integer, db.ForeignKey("improvement_measures.id"), nullable=False)
    priority = db.Column(db.Float, nullable=False)
    reason = db.Column(db.String(500), nullable=False)
    config_version = db.Column(db.Integer, nullable=False)
    active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    __table_args__ = (db.UniqueConstraint("teacher_id", "measure_id"),)

class TaskRecord(db.Model):
    __tablename__ = "improvement_tasks"
    id = db.Column(db.Integer, primary_key=True)
    recommendation_id = db.Column(db.Integer, db.ForeignKey("path_recommendations.id"), nullable=False, index=True)
    phase = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="pending")
    note = db.Column(db.String(500), nullable=False, default="")
    updated_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    __table_args__ = (db.UniqueConstraint("recommendation_id", "phase"), db.CheckConstraint("status IN ('pending','in_progress','completed')"))

from .public import (PublicSource, CollectionSchedule, CollectionRun, PublicDocument,
    PublicDocumentVersion, PublicStatistic, PublicResource, CollectorRuntime)
from .public import PublicArea, PublicDigitalIndicator, OpenResearchDataset, OpenResearchRecord
from .public import PublicRegionalStatistic
