from pathlib import Path
from sqlalchemy.schema import CreateTable, CreateIndex
from sqlalchemy.dialects import mysql, sqlite
from backend.app import create_app
from backend.app.extensions import db
from backend.config import ROOT

def export_schema():
    docs=ROOT/"docs"
    for label,dialect in [("mysql",mysql.dialect()),("sqlite",sqlite.dialect())]:
        statements=["-- Generated from SQLAlchemy models; no database connection or migration performed."]
        for table in db.metadata.sorted_tables:
            statements.append(str(CreateTable(table).compile(dialect=dialect)).strip()+";")
            for index in sorted(table.indexes,key=lambda i:i.name): statements.append(str(CreateIndex(index).compile(dialect=dialect))+";")
        (docs/("schema."+label+".sql")).write_text("\n\n".join(statements)+"\n",encoding="utf-8")
    lines=["# 数据库设计与ER说明","","模型共"+str(len(db.metadata.tables))+"张表，SQL由模型生成；生成不表示已在MySQL运行。主键、外键、唯一键与检查约束以SQL文件为准。","",
           "## 分层","","公开资料：public_sources、collection_schedules、collection_runs、public_documents、public_document_versions、public_education_statistics、public_resources、collector_runtime；原始HTML存data/public_raw并以SHA256关联版本。与个人能力数据的版本独立。\n\nODS：import_batches、ods_raw_records。DWD：dim_*、source_observations、fact_*。DWS：analysis_runs、dws_*。业务：users、auth_sessions、system_settings、improvement_measures、path_recommendations、improvement_tasks。","","## 数据表与字段","","| 表 | 字段（*为主键，?为可空） | 外键 |","|---|---|---|"]
    for table in db.metadata.sorted_tables:
        fields=", ".join(c.name+("*" if c.primary_key else "")+("?" if c.nullable else "")+" "+str(c.type) for c in table.columns)
        foreign=", ".join(c.name+"→"+fk.target_fullname for c in table.columns for fk in c.foreign_keys)
        lines.append("| "+table.name+" | "+fields+" | "+foreign+" |")
    lines+=["","## ER关系","","~~~mermaid","erDiagram"]
    for table in db.metadata.sorted_tables:
        for column in table.columns:
            for fk in column.foreign_keys:
                target=fk.target_fullname.split(".")[0]
                lines.append("    "+target+" ||--o{ "+table.name+' : "'+column.name+'"')
    lines+=["~~~","","## 约束与索引","","教师编号、用户名和学科名称唯一；教师月观察唯一；工具事实按教师/月/来源唯一，场景按教师/月/场景唯一，培训按教师/月/措施唯一。问卷source_key唯一，原始行按批次/行号唯一，分析结果按教师/运行唯一，任务按推荐/阶段唯一。教师、月份、来源及主要外键建立索引。","","教龄、次数、场景编号、考核范围、用户角色和任务状态具有数据库检查约束，应用层另做输入验证。SQLite启用外键；MySQL建议8.0.16以上，utf8mb4。原始/参数/算法摘要使用JSON字段，减少无意义重复；维度名称不复制到事实表。","","## 初始化与重建","","init_db使用create_all建立v1新库，不会迁移旧表。修改模型后需迁移或新建数据库，禁止把create_all当作迁移。reset_demo仅对纯SQLite演示库显式备份重建，含用户维护教师时拒绝。正式数据先备份，再编写必要迁移。"]
    (docs/"database.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
    print("已生成表说明与双数据库建表SQL，表数量：",len(db.metadata.tables))

if __name__=="__main__":
    with create_app().app_context(): export_schema()
