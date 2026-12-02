"""公开资料独立仓库；不向教师行为事实表写入数据。"""
from ..extensions import db
from . import utcnow

class PublicSource(db.Model):
    __tablename__="public_sources"
    id=db.Column(db.String(40),primary_key=True)
    name=db.Column(db.String(160),nullable=False)
    kind=db.Column(db.String(20),nullable=False)
    region_code=db.Column(db.String(12),nullable=False)
    hosts=db.Column(db.JSON,nullable=False)
    entry_urls=db.Column(db.JSON,nullable=False)
    discovery_urls=db.Column(db.JSON,nullable=False)
    enabled=db.Column(db.Boolean,nullable=False,default=True)
    availability=db.Column(db.String(30),nullable=False,default="unknown")
    last_error=db.Column(db.Text)
    last_success=db.Column(db.DateTime)
    parser_version=db.Column(db.String(20),nullable=False,default="1.2")
    public_version=db.Column(db.Integer,nullable=False,default=0)

class CollectionSchedule(db.Model):
    __tablename__="collection_schedules"
    source_id=db.Column(db.String(40),db.ForeignKey("public_sources.id"),primary_key=True)
    enabled=db.Column(db.Boolean,nullable=False,default=False)
    frequency=db.Column(db.String(12),nullable=False,default="daily")
    hour=db.Column(db.Integer,nullable=False,default=8)
    minute=db.Column(db.Integer,nullable=False,default=0)
    weekday=db.Column(db.Integer,nullable=False,default=0)
    timezone=db.Column(db.String(40),nullable=False,default="Asia/Shanghai")
    next_run_at=db.Column(db.DateTime)
    owner_id=db.Column(db.Integer,db.ForeignKey("users.id"))
    updated_at=db.Column(db.DateTime,nullable=False,default=utcnow)
    __table_args__=(db.CheckConstraint("hour >= 0 AND hour <= 23"),db.CheckConstraint("minute >= 0 AND minute <= 59"),db.CheckConstraint("weekday >= 0 AND weekday <= 6"))

class CollectionRun(db.Model):
    __tablename__="collection_runs"
    id=db.Column(db.String(32),primary_key=True)
    source_id=db.Column(db.String(40),db.ForeignKey("public_sources.id"),nullable=False,index=True)
    owner_id=db.Column(db.Integer,db.ForeignKey("users.id"),nullable=False)
    trigger=db.Column(db.String(20),nullable=False)
    request_key=db.Column(db.String(100),nullable=False,unique=True)
    # NULL可重复、1只能一条，SQLite和MySQL均可阻止同源任务重叠。
    active_slot=db.Column(db.Integer)
    parent_id=db.Column(db.String(32),db.ForeignKey("collection_runs.id"))
    status=db.Column(db.String(24),nullable=False,default="queued",index=True)
    stage=db.Column(db.String(40),nullable=False,default="等待采集服务")
    report=db.Column(db.JSON,nullable=False)
    created_at=db.Column(db.DateTime,nullable=False,default=utcnow)
    started_at=db.Column(db.DateTime)
    finished_at=db.Column(db.DateTime)
    __table_args__=(db.UniqueConstraint("source_id","active_slot"),)

class PublicDocument(db.Model):
    __tablename__="public_documents"
    id=db.Column(db.Integer,primary_key=True)
    source_id=db.Column(db.String(40),db.ForeignKey("public_sources.id"),nullable=False,index=True)
    url_hash=db.Column(db.String(64),nullable=False)
    url=db.Column(db.Text,nullable=False)
    title=db.Column(db.String(500),nullable=False)
    etag=db.Column(db.String(255))
    last_modified=db.Column(db.String(255))
    checked_at=db.Column(db.DateTime,nullable=False,default=utcnow)
    current_version_id=db.Column(db.Integer)
    __table_args__=(db.UniqueConstraint("source_id","url_hash"),)

class PublicDocumentVersion(db.Model):
    __tablename__="public_document_versions"
    id=db.Column(db.Integer,primary_key=True)
    document_id=db.Column(db.Integer,db.ForeignKey("public_documents.id"),nullable=False,index=True)
    run_id=db.Column(db.String(32),db.ForeignKey("collection_runs.id"),nullable=False)
    content_hash=db.Column(db.String(64),nullable=False)
    raw_hash=db.Column(db.String(64),nullable=False)
    raw_path=db.Column(db.String(500),nullable=False)
    parser_version=db.Column(db.String(20),nullable=False)
    publication_date=db.Column(db.String(10))
    document_date=db.Column(db.String(10))
    metadata_json=db.Column(db.JSON,nullable=False)
    issues=db.Column(db.JSON,nullable=False)
    collected_at=db.Column(db.DateTime,nullable=False,default=utcnow)
    __table_args__=(db.UniqueConstraint("document_id","content_hash"),)

class PublicStatistic(db.Model):
    __tablename__="public_education_statistics"
    id=db.Column(db.Integer,primary_key=True)
    version_id=db.Column(db.Integer,db.ForeignKey("public_document_versions.id"),nullable=False,index=True)
    region_code=db.Column(db.String(12),nullable=False,index=True)
    stat_year=db.Column(db.Integer,nullable=False,index=True)
    education_stage=db.Column(db.String(30),nullable=False)
    metric=db.Column(db.String(40),nullable=False)
    raw_value=db.Column(db.String(80))
    raw_unit=db.Column(db.String(30))
    value=db.Column(db.Numeric(22,6))
    unit=db.Column(db.String(30),nullable=False)
    evidence=db.Column(db.Text)
    note=db.Column(db.String(300))
    __table_args__=(db.UniqueConstraint("version_id","education_stage","metric"),)

class PublicResource(db.Model):
    __tablename__="public_resources"
    id=db.Column(db.Integer,primary_key=True)
    version_id=db.Column(db.Integer,db.ForeignKey("public_document_versions.id"),nullable=False,index=True)
    resource_type=db.Column(db.String(30),nullable=False)
    publisher=db.Column(db.String(160))
    applicable_region=db.Column(db.String(30),nullable=False)
    audience=db.Column(db.String(500))
    education_stages=db.Column(db.JSON,nullable=False)
    topics=db.Column(db.JSON,nullable=False)
    dimensions=db.Column(db.JSON,nullable=False)
    hours=db.Column(db.Float)
    fee=db.Column(db.String(100))
    valid_until=db.Column(db.String(10))
    validity=db.Column(db.String(30),nullable=False)
    summary=db.Column(db.String(800))
    eligibility_note=db.Column(db.String(500),nullable=False)
    __table_args__=(db.UniqueConstraint("version_id"),)

class CollectorRuntime(db.Model):
    __tablename__="collector_runtime"
    id=db.Column(db.Integer,primary_key=True,default=1)
    pid=db.Column(db.Integer)
    state=db.Column(db.String(30),nullable=False)
    heartbeat_at=db.Column(db.DateTime,nullable=False,default=utcnow)

class PublicArea(db.Model):
    """年鉴统计分区，使用内部编号，不冒充行政区划代码。"""
    __tablename__="public_areas"
    id=db.Column(db.String(12),primary_key=True)
    name=db.Column(db.String(80),nullable=False,unique=True)
    parent_id=db.Column(db.String(12),nullable=False,default="460000")
    note=db.Column(db.String(500),nullable=False)
    version_id=db.Column(db.Integer,db.ForeignKey("public_document_versions.id"),nullable=False)

class PublicDigitalIndicator(db.Model):
    __tablename__="public_digital_indicators"
    id=db.Column(db.Integer,primary_key=True)
    version_id=db.Column(db.Integer,db.ForeignKey("public_document_versions.id"),nullable=False,index=True)
    region_code=db.Column(db.String(12),nullable=False)
    key=db.Column(db.String(80),nullable=False)
    name=db.Column(db.String(160),nullable=False)
    year=db.Column(db.Integer)
    period=db.Column(db.String(120),nullable=False)
    value=db.Column(db.Numeric(24,4),nullable=False)
    unit=db.Column(db.String(30),nullable=False)
    qualifier=db.Column(db.String(30),nullable=False,default="原文值")
    evidence=db.Column(db.Text,nullable=False)
    note=db.Column(db.String(500),nullable=False)
    __table_args__=(db.UniqueConstraint("version_id","key","period"),)

class OpenResearchDataset(db.Model):
    __tablename__="open_research_datasets"
    id=db.Column(db.Integer,primary_key=True)
    version_id=db.Column(db.Integer,db.ForeignKey("public_document_versions.id"),nullable=False,unique=True)
    name=db.Column(db.String(300),nullable=False)
    population=db.Column(db.String(300),nullable=False)
    licence=db.Column(db.String(100),nullable=False)
    licence_url=db.Column(db.String(300),nullable=False)
    attribution=db.Column(db.String(700),nullable=False)
    sample_count=db.Column(db.Integer,nullable=False)
    expected_count=db.Column(db.Integer)
    description=db.Column(db.Text,nullable=False)
    files=db.Column(db.JSON,nullable=False)
    summary=db.Column(db.JSON,nullable=False)

class OpenResearchRecord(db.Model):
    __tablename__="open_research_records"
    id=db.Column(db.Integer,primary_key=True)
    dataset_id=db.Column(db.Integer,db.ForeignKey("open_research_datasets.id"),nullable=False,index=True)
    row_number=db.Column(db.Integer,nullable=False)
    values=db.Column(db.JSON,nullable=False)
    __table_args__=(db.UniqueConstraint("dataset_id","row_number"),)

class PublicRegionalStatistic(db.Model):
    """年鉴事实按统计分区、年度、学段保存，保留公报事实的原有唯一键。"""
    __tablename__="public_regional_statistics"
    id=db.Column(db.Integer,primary_key=True)
    version_id=db.Column(db.Integer,db.ForeignKey("public_document_versions.id"),nullable=False,index=True)
    region_code=db.Column(db.String(12),nullable=False,index=True)
    stat_year=db.Column(db.Integer,nullable=False,index=True)
    education_stage=db.Column(db.String(30),nullable=False)
    metric=db.Column(db.String(40),nullable=False)
    raw_value=db.Column(db.String(80))
    raw_unit=db.Column(db.String(30))
    value=db.Column(db.Numeric(22,6))
    unit=db.Column(db.String(30),nullable=False)
    evidence=db.Column(db.Text)
    note=db.Column(db.String(500))
    __table_args__=(db.UniqueConstraint("version_id","region_code","stat_year","education_stage","metric"),)
