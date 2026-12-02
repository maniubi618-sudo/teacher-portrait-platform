# 数据库设计与ER说明

模型共35张表，SQL由模型生成；生成不表示已在MySQL运行。主键、外键、唯一键与检查约束以SQL文件为准。

## 分层

公开资料：public_sources、collection_schedules、collection_runs、public_documents、public_document_versions、public_education_statistics、public_resources、collector_runtime；新增public_areas（年鉴原列内部地区）、public_regional_statistics（市县原表事实）、public_digital_indicators（带时期与限定词的背景指标）、open_research_datasets与open_research_records（独立外部样本，无本地教师外键）；原始HTML/PDF/CSV存data/public_raw并以SHA256关联版本。与个人能力数据的版本独立。

ODS：import_batches、ods_raw_records。DWD：dim_*、source_observations、fact_*。DWS：analysis_runs、dws_*。业务：users、auth_sessions、system_settings、improvement_measures、path_recommendations、improvement_tasks。

## 数据表与字段

| 表 | 字段（*为主键，?为可空） | 外键 |
|---|---|---|
| analysis_runs | id* INTEGER, cache_key VARCHAR(64), data_version INTEGER, method_version INTEGER, scope_key VARCHAR(80), parameters JSON, summary JSON, created_at DATETIME |  |
| collector_runtime | id* INTEGER, pid? INTEGER, state VARCHAR(30), heartbeat_at DATETIME |  |
| dim_region | id* VARCHAR(12), name VARCHAR(80), level VARCHAR(16), parent_id? VARCHAR(12) | parent_id→dim_region.id |
| dim_subject | id* INTEGER, name VARCHAR(40) |  |
| dim_time | id* DATE, year INTEGER, month INTEGER, label VARCHAR(7) |  |
| improvement_measures | id* INTEGER, title VARCHAR(120), dimension INTEGER, stages JSON, subjects JSON, hours FLOAT, difficulty INTEGER, resources VARCHAR(300), goal VARCHAR(300), expected_benefit FLOAT |  |
| public_sources | id* VARCHAR(40), name VARCHAR(160), kind VARCHAR(20), region_code VARCHAR(12), hosts JSON, entry_urls JSON, discovery_urls JSON, enabled BOOLEAN, availability VARCHAR(30), last_error? TEXT, last_success? DATETIME, parser_version VARCHAR(20), public_version INTEGER |  |
| system_settings | id* INTEGER, payload JSON |  |
| dim_school | id* INTEGER, name VARCHAR(120), region_id VARCHAR(12), demo BOOLEAN | region_id→dim_region.id |
| public_documents | id* INTEGER, source_id VARCHAR(40), url_hash VARCHAR(64), url TEXT, title VARCHAR(500), etag? VARCHAR(255), last_modified? VARCHAR(255), checked_at DATETIME, current_version_id? INTEGER | source_id→public_sources.id |
| dim_teacher | id* INTEGER, code VARCHAR(40), name VARCHAR(80), school_id INTEGER, subject_id INTEGER, grade VARCHAR(20), teaching_years INTEGER, stage VARCHAR(40), active BOOLEAN, demo BOOLEAN | school_id→dim_school.id, subject_id→dim_subject.id |
| dws_development_indices | id* INTEGER, teacher_id INTEGER, run_id INTEGER, value FLOAT | teacher_id→dim_teacher.id, run_id→analysis_runs.id |
| dws_evaluations | id* INTEGER, teacher_id INTEGER, run_id INTEGER, features JSON, score? FLOAT, level VARCHAR(20), evidence JSON | teacher_id→dim_teacher.id, run_id→analysis_runs.id |
| dws_portraits | id* INTEGER, teacher_id INTEGER, run_id INTEGER, cluster_id INTEGER, label VARCHAR(100) | teacher_id→dim_teacher.id, run_id→analysis_runs.id |
| fact_ai_scene | id* INTEGER, teacher_id INTEGER, month_id DATE, scene INTEGER, count INTEGER | teacher_id→dim_teacher.id, month_id→dim_time.id |
| fact_questionnaire | id* INTEGER, teacher_id INTEGER, month_id DATE, assessment_date DATE, answers JSON, submitted_at DATETIME, source_key VARCHAR(100) | teacher_id→dim_teacher.id, month_id→dim_time.id |
| fact_tool_usage | id* INTEGER, teacher_id INTEGER, month_id DATE, source VARCHAR(40), count INTEGER | teacher_id→dim_teacher.id, month_id→dim_time.id |
| fact_training | id* INTEGER, teacher_id INTEGER, month_id DATE, measure_id INTEGER, hours FLOAT, completed BOOLEAN, exam_score? FLOAT | teacher_id→dim_teacher.id, month_id→dim_time.id, measure_id→improvement_measures.id |
| path_recommendations | id* INTEGER, teacher_id INTEGER, measure_id INTEGER, priority FLOAT, reason VARCHAR(500), config_version INTEGER, active BOOLEAN, created_at DATETIME | teacher_id→dim_teacher.id, measure_id→improvement_measures.id |
| source_observations | id* INTEGER, teacher_id INTEGER, month_id DATE, tools_observed BOOLEAN, scenes_observed BOOLEAN, training_observed BOOLEAN | teacher_id→dim_teacher.id, month_id→dim_time.id |
| users | id* INTEGER, username VARCHAR(40), password_hash VARCHAR(256), display_name VARCHAR(80), role VARCHAR(20), school_id? INTEGER, region_id? VARCHAR(12), teacher_id? INTEGER, active BOOLEAN | school_id→dim_school.id, region_id→dim_region.id, teacher_id→dim_teacher.id |
| auth_sessions | token_hash* VARCHAR(64), user_id INTEGER, expires_at DATETIME, created_at DATETIME | user_id→users.id |
| collection_runs | id* VARCHAR(32), source_id VARCHAR(40), owner_id INTEGER, trigger VARCHAR(20), request_key VARCHAR(100), active_slot? INTEGER, parent_id? VARCHAR(32), status VARCHAR(24), stage VARCHAR(40), report JSON, created_at DATETIME, started_at? DATETIME, finished_at? DATETIME | source_id→public_sources.id, owner_id→users.id, parent_id→collection_runs.id |
| collection_schedules | source_id* VARCHAR(40), enabled BOOLEAN, frequency VARCHAR(12), hour INTEGER, minute INTEGER, weekday INTEGER, timezone VARCHAR(40), next_run_at? DATETIME, owner_id? INTEGER, updated_at DATETIME | source_id→public_sources.id, owner_id→users.id |
| import_batches | id* VARCHAR(32), filename VARCHAR(255), file_hash VARCHAR(64), kind VARCHAR(40), scope_key VARCHAR(80), uploader_id? INTEGER, status VARCHAR(20), report JSON, created_at DATETIME | uploader_id→users.id |
| improvement_tasks | id* INTEGER, recommendation_id INTEGER, phase INTEGER, status VARCHAR(20), note VARCHAR(500), updated_at DATETIME | recommendation_id→path_recommendations.id |
| ods_raw_records | id* INTEGER, batch_id VARCHAR(32), row_number INTEGER, payload JSON, cleaned? JSON, issues JSON, state VARCHAR(20) | batch_id→import_batches.id |
| public_document_versions | id* INTEGER, document_id INTEGER, run_id VARCHAR(32), content_hash VARCHAR(64), raw_hash VARCHAR(64), raw_path VARCHAR(500), parser_version VARCHAR(20), publication_date? VARCHAR(10), document_date? VARCHAR(10), metadata_json JSON, issues JSON, collected_at DATETIME | document_id→public_documents.id, run_id→collection_runs.id |
| open_research_datasets | id* INTEGER, version_id INTEGER, name VARCHAR(300), population VARCHAR(300), licence VARCHAR(100), licence_url VARCHAR(300), attribution VARCHAR(700), sample_count INTEGER, expected_count? INTEGER, description TEXT, files JSON, summary JSON | version_id→public_document_versions.id |
| public_areas | id* VARCHAR(12), name VARCHAR(80), parent_id VARCHAR(12), note VARCHAR(500), version_id INTEGER | version_id→public_document_versions.id |
| public_digital_indicators | id* INTEGER, version_id INTEGER, region_code VARCHAR(12), key VARCHAR(80), name VARCHAR(160), year? INTEGER, period VARCHAR(120), value NUMERIC(24, 4), unit VARCHAR(30), qualifier VARCHAR(30), evidence TEXT, note VARCHAR(500) | version_id→public_document_versions.id |
| public_education_statistics | id* INTEGER, version_id INTEGER, region_code VARCHAR(12), stat_year INTEGER, education_stage VARCHAR(30), metric VARCHAR(40), raw_value? VARCHAR(80), raw_unit? VARCHAR(30), value? NUMERIC(22, 6), unit VARCHAR(30), evidence? TEXT, note? VARCHAR(300) | version_id→public_document_versions.id |
| public_regional_statistics | id* INTEGER, version_id INTEGER, region_code VARCHAR(12), stat_year INTEGER, education_stage VARCHAR(30), metric VARCHAR(40), raw_value? VARCHAR(80), raw_unit? VARCHAR(30), value? NUMERIC(22, 6), unit VARCHAR(30), evidence? TEXT, note? VARCHAR(500) | version_id→public_document_versions.id |
| public_resources | id* INTEGER, version_id INTEGER, resource_type VARCHAR(30), publisher? VARCHAR(160), applicable_region VARCHAR(30), audience? VARCHAR(500), education_stages JSON, topics JSON, dimensions JSON, hours? FLOAT, fee? VARCHAR(100), valid_until? VARCHAR(10), validity VARCHAR(30), summary? VARCHAR(800), eligibility_note VARCHAR(500) | version_id→public_document_versions.id |
| open_research_records | id* INTEGER, dataset_id INTEGER, row_number INTEGER, values JSON | dataset_id→open_research_datasets.id |

## ER关系

~~~mermaid
erDiagram
    dim_region ||--o{ dim_region : "parent_id"
    dim_region ||--o{ dim_school : "region_id"
    public_sources ||--o{ public_documents : "source_id"
    dim_school ||--o{ dim_teacher : "school_id"
    dim_subject ||--o{ dim_teacher : "subject_id"
    dim_teacher ||--o{ dws_development_indices : "teacher_id"
    analysis_runs ||--o{ dws_development_indices : "run_id"
    dim_teacher ||--o{ dws_evaluations : "teacher_id"
    analysis_runs ||--o{ dws_evaluations : "run_id"
    dim_teacher ||--o{ dws_portraits : "teacher_id"
    analysis_runs ||--o{ dws_portraits : "run_id"
    dim_teacher ||--o{ fact_ai_scene : "teacher_id"
    dim_time ||--o{ fact_ai_scene : "month_id"
    dim_teacher ||--o{ fact_questionnaire : "teacher_id"
    dim_time ||--o{ fact_questionnaire : "month_id"
    dim_teacher ||--o{ fact_tool_usage : "teacher_id"
    dim_time ||--o{ fact_tool_usage : "month_id"
    dim_teacher ||--o{ fact_training : "teacher_id"
    dim_time ||--o{ fact_training : "month_id"
    improvement_measures ||--o{ fact_training : "measure_id"
    dim_teacher ||--o{ path_recommendations : "teacher_id"
    improvement_measures ||--o{ path_recommendations : "measure_id"
    dim_teacher ||--o{ source_observations : "teacher_id"
    dim_time ||--o{ source_observations : "month_id"
    dim_school ||--o{ users : "school_id"
    dim_region ||--o{ users : "region_id"
    dim_teacher ||--o{ users : "teacher_id"
    users ||--o{ auth_sessions : "user_id"
    public_sources ||--o{ collection_runs : "source_id"
    users ||--o{ collection_runs : "owner_id"
    collection_runs ||--o{ collection_runs : "parent_id"
    public_sources ||--o{ collection_schedules : "source_id"
    users ||--o{ collection_schedules : "owner_id"
    users ||--o{ import_batches : "uploader_id"
    path_recommendations ||--o{ improvement_tasks : "recommendation_id"
    import_batches ||--o{ ods_raw_records : "batch_id"
    public_documents ||--o{ public_document_versions : "document_id"
    collection_runs ||--o{ public_document_versions : "run_id"
    public_document_versions ||--o{ open_research_datasets : "version_id"
    public_document_versions ||--o{ public_areas : "version_id"
    public_document_versions ||--o{ public_digital_indicators : "version_id"
    public_document_versions ||--o{ public_education_statistics : "version_id"
    public_document_versions ||--o{ public_regional_statistics : "version_id"
    public_document_versions ||--o{ public_resources : "version_id"
    open_research_datasets ||--o{ open_research_records : "dataset_id"
~~~

## 约束与索引

教师编号、用户名和学科名称唯一；教师月观察唯一；工具事实按教师/月/来源唯一，场景按教师/月/场景唯一，培训按教师/月/措施唯一。问卷source_key唯一，原始行按批次/行号唯一，分析结果按教师/运行唯一，任务按推荐/阶段唯一。教师、月份、来源及主要外键建立索引。

教龄、次数、场景编号、考核范围、用户角色和任务状态具有数据库检查约束，应用层另做输入验证。SQLite启用外键；MySQL建议8.0.16以上，utf8mb4。原始/参数/算法摘要使用JSON字段，减少无意义重复；维度名称不复制到事实表。

## 初始化与重建

init_db使用create_all建立v1新库，不会迁移旧表。修改模型后需迁移或新建数据库，禁止把create_all当作迁移。reset_demo仅对纯SQLite演示库显式备份重建，含用户维护教师时拒绝。正式数据先备份，再编写必要迁移。

## 公开补充表与版本

- public_areas保存年鉴原列地区名；HN前缀为内部编号，不覆盖dim_region中的行政代码。
- public_regional_statistics唯一键为版本/地区/年度/学段/指标，保留原值、换算值、单位、证据。旧省级统计表约束保持兼容；查询层逐字段合并来源，不通过重建旧库扩展。
- public_digital_indicators保留地区/时期/限定词/单位，不能直接用累计值计算年度覆盖率。
- open_research_datasets关联原文版本与开放许可；open_research_records仅关联dataset_id，唯一键为数据集/CSV原始行号。不与Teacher、问卷事实或画像结果关联。
- PDF文本/OCR缓存按内容SHA256命名；公开原件重放另存原下载时间与acquisition_mode，不伪装为新实时采集。

新增五表采用create_all增量创建，不重建既有表，重复初始化不产生重复来源。35表完整DDL已重新生成；MySQL 8实际运行未验证。
