-- Generated from SQLAlchemy models; no database connection or migration performed.

CREATE TABLE analysis_runs (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	cache_key VARCHAR(64) NOT NULL, 
	data_version INTEGER NOT NULL, 
	method_version INTEGER NOT NULL, 
	scope_key VARCHAR(80) NOT NULL, 
	parameters JSON NOT NULL, 
	summary JSON NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (cache_key)
);

CREATE TABLE collector_runtime (
	id INTEGER NOT NULL, 
	pid INTEGER, 
	state VARCHAR(30) NOT NULL, 
	heartbeat_at DATETIME NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE dim_region (
	id VARCHAR(12) NOT NULL, 
	name VARCHAR(80) NOT NULL, 
	level VARCHAR(16) NOT NULL, 
	parent_id VARCHAR(12), 
	PRIMARY KEY (id), 
	FOREIGN KEY(parent_id) REFERENCES dim_region (id)
);

CREATE INDEX ix_dim_region_parent_id ON dim_region (parent_id);

CREATE TABLE dim_subject (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	name VARCHAR(40) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (name)
);

CREATE TABLE dim_time (
	id DATE NOT NULL, 
	year INTEGER NOT NULL, 
	month INTEGER NOT NULL, 
	label VARCHAR(7) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (label)
);

CREATE TABLE improvement_measures (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	title VARCHAR(120) NOT NULL, 
	dimension INTEGER NOT NULL, 
	stages JSON NOT NULL, 
	subjects JSON NOT NULL, 
	hours FLOAT NOT NULL, 
	difficulty INTEGER NOT NULL, 
	resources VARCHAR(300) NOT NULL, 
	goal VARCHAR(300) NOT NULL, 
	expected_benefit FLOAT NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE public_sources (
	id VARCHAR(40) NOT NULL, 
	name VARCHAR(160) NOT NULL, 
	kind VARCHAR(20) NOT NULL, 
	region_code VARCHAR(12) NOT NULL, 
	hosts JSON NOT NULL, 
	entry_urls JSON NOT NULL, 
	discovery_urls JSON NOT NULL, 
	enabled BOOL NOT NULL, 
	availability VARCHAR(30) NOT NULL, 
	last_error TEXT, 
	last_success DATETIME, 
	parser_version VARCHAR(20) NOT NULL, 
	public_version INTEGER NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE system_settings (
	id INTEGER NOT NULL, 
	payload JSON NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE dim_school (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	name VARCHAR(120) NOT NULL, 
	region_id VARCHAR(12) NOT NULL, 
	demo BOOL NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (name), 
	FOREIGN KEY(region_id) REFERENCES dim_region (id)
);

CREATE INDEX ix_dim_school_region_id ON dim_school (region_id);

CREATE TABLE public_documents (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	source_id VARCHAR(40) NOT NULL, 
	url_hash VARCHAR(64) NOT NULL, 
	url TEXT NOT NULL, 
	title VARCHAR(500) NOT NULL, 
	etag VARCHAR(255), 
	last_modified VARCHAR(255), 
	checked_at DATETIME NOT NULL, 
	current_version_id INTEGER, 
	PRIMARY KEY (id), 
	UNIQUE (source_id, url_hash), 
	FOREIGN KEY(source_id) REFERENCES public_sources (id)
);

CREATE INDEX ix_public_documents_source_id ON public_documents (source_id);

CREATE TABLE dim_teacher (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	code VARCHAR(40) NOT NULL, 
	name VARCHAR(80) NOT NULL, 
	school_id INTEGER NOT NULL, 
	subject_id INTEGER NOT NULL, 
	grade VARCHAR(20) NOT NULL, 
	teaching_years INTEGER NOT NULL, 
	stage VARCHAR(40) NOT NULL, 
	active BOOL NOT NULL, 
	demo BOOL NOT NULL, 
	PRIMARY KEY (id), 
	CHECK (teaching_years >= 0 AND teaching_years <= 50), 
	UNIQUE (code), 
	FOREIGN KEY(school_id) REFERENCES dim_school (id), 
	FOREIGN KEY(subject_id) REFERENCES dim_subject (id)
);

CREATE INDEX ix_dim_teacher_school_id ON dim_teacher (school_id);

CREATE INDEX ix_dim_teacher_subject_id ON dim_teacher (subject_id);

CREATE TABLE dws_development_indices (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	teacher_id INTEGER NOT NULL, 
	run_id INTEGER NOT NULL, 
	value FLOAT NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (teacher_id, run_id), 
	FOREIGN KEY(teacher_id) REFERENCES dim_teacher (id), 
	FOREIGN KEY(run_id) REFERENCES analysis_runs (id)
);

CREATE INDEX ix_dws_development_indices_teacher_id ON dws_development_indices (teacher_id);

CREATE TABLE dws_evaluations (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	teacher_id INTEGER NOT NULL, 
	run_id INTEGER NOT NULL, 
	features JSON NOT NULL, 
	score FLOAT, 
	level VARCHAR(20) NOT NULL, 
	evidence JSON NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (teacher_id, run_id), 
	FOREIGN KEY(teacher_id) REFERENCES dim_teacher (id), 
	FOREIGN KEY(run_id) REFERENCES analysis_runs (id)
);

CREATE INDEX ix_dws_evaluations_run_id ON dws_evaluations (run_id);

CREATE INDEX ix_dws_evaluations_teacher_id ON dws_evaluations (teacher_id);

CREATE TABLE dws_portraits (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	teacher_id INTEGER NOT NULL, 
	run_id INTEGER NOT NULL, 
	cluster_id INTEGER NOT NULL, 
	label VARCHAR(100) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (teacher_id, run_id), 
	FOREIGN KEY(teacher_id) REFERENCES dim_teacher (id), 
	FOREIGN KEY(run_id) REFERENCES analysis_runs (id)
);

CREATE INDEX ix_dws_portraits_teacher_id ON dws_portraits (teacher_id);

CREATE TABLE fact_ai_scene (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	teacher_id INTEGER NOT NULL, 
	month_id DATE NOT NULL, 
	scene INTEGER NOT NULL, 
	count INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (teacher_id, month_id, scene), 
	CHECK (count >= 0), 
	CHECK (scene >= 0 AND scene < 6), 
	FOREIGN KEY(teacher_id) REFERENCES dim_teacher (id), 
	FOREIGN KEY(month_id) REFERENCES dim_time (id)
);

CREATE INDEX ix_fact_ai_scene_month_id ON fact_ai_scene (month_id);

CREATE INDEX ix_fact_ai_scene_teacher_id ON fact_ai_scene (teacher_id);

CREATE TABLE fact_questionnaire (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	teacher_id INTEGER NOT NULL, 
	month_id DATE NOT NULL, 
	assessment_date DATE NOT NULL, 
	answers JSON NOT NULL, 
	submitted_at DATETIME NOT NULL, 
	source_key VARCHAR(100) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(teacher_id) REFERENCES dim_teacher (id), 
	FOREIGN KEY(month_id) REFERENCES dim_time (id), 
	UNIQUE (source_key)
);

CREATE INDEX ix_fact_questionnaire_assessment_date ON fact_questionnaire (assessment_date);

CREATE INDEX ix_fact_questionnaire_month_id ON fact_questionnaire (month_id);

CREATE INDEX ix_fact_questionnaire_teacher_id ON fact_questionnaire (teacher_id);

CREATE TABLE fact_tool_usage (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	teacher_id INTEGER NOT NULL, 
	month_id DATE NOT NULL, 
	source VARCHAR(40) NOT NULL, 
	count INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (teacher_id, month_id, source), 
	CHECK (count >= 0), 
	FOREIGN KEY(teacher_id) REFERENCES dim_teacher (id), 
	FOREIGN KEY(month_id) REFERENCES dim_time (id)
);

CREATE INDEX ix_fact_tool_usage_month_id ON fact_tool_usage (month_id);

CREATE INDEX ix_fact_tool_usage_teacher_id ON fact_tool_usage (teacher_id);

CREATE TABLE fact_training (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	teacher_id INTEGER NOT NULL, 
	month_id DATE NOT NULL, 
	measure_id INTEGER NOT NULL, 
	hours FLOAT NOT NULL, 
	completed BOOL NOT NULL, 
	exam_score FLOAT, 
	PRIMARY KEY (id), 
	UNIQUE (teacher_id, month_id, measure_id), 
	CHECK (hours >= 0), 
	CHECK (exam_score IS NULL OR (exam_score >= 0 AND exam_score <= 100)), 
	FOREIGN KEY(teacher_id) REFERENCES dim_teacher (id), 
	FOREIGN KEY(month_id) REFERENCES dim_time (id), 
	FOREIGN KEY(measure_id) REFERENCES improvement_measures (id)
);

CREATE INDEX ix_fact_training_month_id ON fact_training (month_id);

CREATE INDEX ix_fact_training_teacher_id ON fact_training (teacher_id);

CREATE TABLE path_recommendations (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	teacher_id INTEGER NOT NULL, 
	measure_id INTEGER NOT NULL, 
	priority FLOAT NOT NULL, 
	reason VARCHAR(500) NOT NULL, 
	config_version INTEGER NOT NULL, 
	active BOOL NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (teacher_id, measure_id), 
	FOREIGN KEY(teacher_id) REFERENCES dim_teacher (id), 
	FOREIGN KEY(measure_id) REFERENCES improvement_measures (id)
);

CREATE INDEX ix_path_recommendations_teacher_id ON path_recommendations (teacher_id);

CREATE TABLE source_observations (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	teacher_id INTEGER NOT NULL, 
	month_id DATE NOT NULL, 
	tools_observed BOOL NOT NULL, 
	scenes_observed BOOL NOT NULL, 
	training_observed BOOL NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (teacher_id, month_id), 
	FOREIGN KEY(teacher_id) REFERENCES dim_teacher (id), 
	FOREIGN KEY(month_id) REFERENCES dim_time (id)
);

CREATE INDEX ix_source_observations_month_id ON source_observations (month_id);

CREATE INDEX ix_source_observations_teacher_id ON source_observations (teacher_id);

CREATE TABLE users (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	username VARCHAR(40) NOT NULL, 
	password_hash VARCHAR(256) NOT NULL, 
	display_name VARCHAR(80) NOT NULL, 
	`role` VARCHAR(20) NOT NULL, 
	school_id INTEGER, 
	region_id VARCHAR(12), 
	teacher_id INTEGER, 
	active BOOL NOT NULL, 
	PRIMARY KEY (id), 
	CHECK (role IN ('admin','researcher','teacher','authority')), 
	UNIQUE (username), 
	FOREIGN KEY(school_id) REFERENCES dim_school (id), 
	FOREIGN KEY(region_id) REFERENCES dim_region (id), 
	FOREIGN KEY(teacher_id) REFERENCES dim_teacher (id)
);

CREATE TABLE auth_sessions (
	token_hash VARCHAR(64) NOT NULL, 
	user_id INTEGER NOT NULL, 
	expires_at DATETIME NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (token_hash), 
	FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE INDEX ix_auth_sessions_user_id ON auth_sessions (user_id);

CREATE TABLE collection_runs (
	id VARCHAR(32) NOT NULL, 
	source_id VARCHAR(40) NOT NULL, 
	owner_id INTEGER NOT NULL, 
	`trigger` VARCHAR(20) NOT NULL, 
	request_key VARCHAR(100) NOT NULL, 
	active_slot INTEGER, 
	parent_id VARCHAR(32), 
	status VARCHAR(24) NOT NULL, 
	stage VARCHAR(40) NOT NULL, 
	report JSON NOT NULL, 
	created_at DATETIME NOT NULL, 
	started_at DATETIME, 
	finished_at DATETIME, 
	PRIMARY KEY (id), 
	UNIQUE (source_id, active_slot), 
	FOREIGN KEY(source_id) REFERENCES public_sources (id), 
	FOREIGN KEY(owner_id) REFERENCES users (id), 
	UNIQUE (request_key), 
	FOREIGN KEY(parent_id) REFERENCES collection_runs (id)
);

CREATE INDEX ix_collection_runs_source_id ON collection_runs (source_id);

CREATE INDEX ix_collection_runs_status ON collection_runs (status);

CREATE TABLE collection_schedules (
	source_id VARCHAR(40) NOT NULL, 
	enabled BOOL NOT NULL, 
	frequency VARCHAR(12) NOT NULL, 
	hour INTEGER NOT NULL, 
	minute INTEGER NOT NULL, 
	weekday INTEGER NOT NULL, 
	timezone VARCHAR(40) NOT NULL, 
	next_run_at DATETIME, 
	owner_id INTEGER, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (source_id), 
	CHECK (hour >= 0 AND hour <= 23), 
	CHECK (minute >= 0 AND minute <= 59), 
	CHECK (weekday >= 0 AND weekday <= 6), 
	FOREIGN KEY(source_id) REFERENCES public_sources (id), 
	FOREIGN KEY(owner_id) REFERENCES users (id)
);

CREATE TABLE import_batches (
	id VARCHAR(32) NOT NULL, 
	filename VARCHAR(255) NOT NULL, 
	file_hash VARCHAR(64) NOT NULL, 
	kind VARCHAR(40) NOT NULL, 
	scope_key VARCHAR(80) NOT NULL, 
	uploader_id INTEGER, 
	status VARCHAR(20) NOT NULL, 
	report JSON NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (file_hash, kind, scope_key), 
	FOREIGN KEY(uploader_id) REFERENCES users (id)
);

CREATE TABLE improvement_tasks (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	recommendation_id INTEGER NOT NULL, 
	phase INTEGER NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	note VARCHAR(500) NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (recommendation_id, phase), 
	CHECK (status IN ('pending','in_progress','completed')), 
	FOREIGN KEY(recommendation_id) REFERENCES path_recommendations (id)
);

CREATE INDEX ix_improvement_tasks_recommendation_id ON improvement_tasks (recommendation_id);

CREATE TABLE ods_raw_records (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	batch_id VARCHAR(32) NOT NULL, 
	`row_number` INTEGER NOT NULL, 
	payload JSON NOT NULL, 
	cleaned JSON, 
	issues JSON NOT NULL, 
	state VARCHAR(20) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (batch_id, `row_number`), 
	FOREIGN KEY(batch_id) REFERENCES import_batches (id)
);

CREATE INDEX ix_ods_raw_records_batch_id ON ods_raw_records (batch_id);

CREATE TABLE public_document_versions (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	document_id INTEGER NOT NULL, 
	run_id VARCHAR(32) NOT NULL, 
	content_hash VARCHAR(64) NOT NULL, 
	raw_hash VARCHAR(64) NOT NULL, 
	raw_path VARCHAR(500) NOT NULL, 
	parser_version VARCHAR(20) NOT NULL, 
	publication_date VARCHAR(10), 
	document_date VARCHAR(10), 
	metadata_json JSON NOT NULL, 
	issues JSON NOT NULL, 
	collected_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (document_id, content_hash), 
	FOREIGN KEY(document_id) REFERENCES public_documents (id), 
	FOREIGN KEY(run_id) REFERENCES collection_runs (id)
);

CREATE INDEX ix_public_document_versions_document_id ON public_document_versions (document_id);

CREATE TABLE open_research_datasets (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	version_id INTEGER NOT NULL, 
	name VARCHAR(300) NOT NULL, 
	population VARCHAR(300) NOT NULL, 
	licence VARCHAR(100) NOT NULL, 
	licence_url VARCHAR(300) NOT NULL, 
	attribution VARCHAR(700) NOT NULL, 
	sample_count INTEGER NOT NULL, 
	expected_count INTEGER, 
	description TEXT NOT NULL, 
	files JSON NOT NULL, 
	summary JSON NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (version_id), 
	FOREIGN KEY(version_id) REFERENCES public_document_versions (id)
);

CREATE TABLE public_areas (
	id VARCHAR(12) NOT NULL, 
	name VARCHAR(80) NOT NULL, 
	parent_id VARCHAR(12) NOT NULL, 
	note VARCHAR(500) NOT NULL, 
	version_id INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (name), 
	FOREIGN KEY(version_id) REFERENCES public_document_versions (id)
);

CREATE TABLE public_digital_indicators (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	version_id INTEGER NOT NULL, 
	region_code VARCHAR(12) NOT NULL, 
	`key` VARCHAR(80) NOT NULL, 
	name VARCHAR(160) NOT NULL, 
	year INTEGER, 
	period VARCHAR(120) NOT NULL, 
	value NUMERIC(24, 4) NOT NULL, 
	unit VARCHAR(30) NOT NULL, 
	qualifier VARCHAR(30) NOT NULL, 
	evidence TEXT NOT NULL, 
	note VARCHAR(500) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (version_id, `key`, period), 
	FOREIGN KEY(version_id) REFERENCES public_document_versions (id)
);

CREATE INDEX ix_public_digital_indicators_version_id ON public_digital_indicators (version_id);

CREATE TABLE public_education_statistics (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	version_id INTEGER NOT NULL, 
	region_code VARCHAR(12) NOT NULL, 
	stat_year INTEGER NOT NULL, 
	education_stage VARCHAR(30) NOT NULL, 
	metric VARCHAR(40) NOT NULL, 
	raw_value VARCHAR(80), 
	raw_unit VARCHAR(30), 
	value NUMERIC(22, 6), 
	unit VARCHAR(30) NOT NULL, 
	evidence TEXT, 
	note VARCHAR(300), 
	PRIMARY KEY (id), 
	UNIQUE (version_id, education_stage, metric), 
	FOREIGN KEY(version_id) REFERENCES public_document_versions (id)
);

CREATE INDEX ix_public_education_statistics_region_code ON public_education_statistics (region_code);

CREATE INDEX ix_public_education_statistics_stat_year ON public_education_statistics (stat_year);

CREATE INDEX ix_public_education_statistics_version_id ON public_education_statistics (version_id);

CREATE TABLE public_regional_statistics (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	version_id INTEGER NOT NULL, 
	region_code VARCHAR(12) NOT NULL, 
	stat_year INTEGER NOT NULL, 
	education_stage VARCHAR(30) NOT NULL, 
	metric VARCHAR(40) NOT NULL, 
	raw_value VARCHAR(80), 
	raw_unit VARCHAR(30), 
	value NUMERIC(22, 6), 
	unit VARCHAR(30) NOT NULL, 
	evidence TEXT, 
	note VARCHAR(500), 
	PRIMARY KEY (id), 
	UNIQUE (version_id, region_code, stat_year, education_stage, metric), 
	FOREIGN KEY(version_id) REFERENCES public_document_versions (id)
);

CREATE INDEX ix_public_regional_statistics_region_code ON public_regional_statistics (region_code);

CREATE INDEX ix_public_regional_statistics_stat_year ON public_regional_statistics (stat_year);

CREATE INDEX ix_public_regional_statistics_version_id ON public_regional_statistics (version_id);

CREATE TABLE public_resources (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	version_id INTEGER NOT NULL, 
	resource_type VARCHAR(30) NOT NULL, 
	publisher VARCHAR(160), 
	applicable_region VARCHAR(30) NOT NULL, 
	audience VARCHAR(500), 
	education_stages JSON NOT NULL, 
	topics JSON NOT NULL, 
	dimensions JSON NOT NULL, 
	hours FLOAT, 
	fee VARCHAR(100), 
	valid_until VARCHAR(10), 
	validity VARCHAR(30) NOT NULL, 
	summary VARCHAR(800), 
	eligibility_note VARCHAR(500) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (version_id), 
	FOREIGN KEY(version_id) REFERENCES public_document_versions (id)
);

CREATE INDEX ix_public_resources_version_id ON public_resources (version_id);

CREATE TABLE open_research_records (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	dataset_id INTEGER NOT NULL, 
	`row_number` INTEGER NOT NULL, 
	`values` JSON NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (dataset_id, `row_number`), 
	FOREIGN KEY(dataset_id) REFERENCES open_research_datasets (id)
);

CREATE INDEX ix_open_research_records_dataset_id ON open_research_records (dataset_id);
