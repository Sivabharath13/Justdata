-- Core application tables (create them as Laravel migrations; this file is the reference)
-- Works on XAMPP MariaDB 10.11 (JSON = LONGTEXT alias with a JSON_VALID check) and MySQL 8.
CREATE TABLE users (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(120) NOT NULL, email VARCHAR(190) NOT NULL UNIQUE,
  password VARCHAR(255) NOT NULL, plan VARCHAR(30) DEFAULT 'free',
  created_at TIMESTAMP NULL, updated_at TIMESTAMP NULL);

CREATE TABLE datasets (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  user_id BIGINT UNSIGNED NOT NULL, name VARCHAR(190) NOT NULL,
  source_type ENUM('csv','excel','mysql') NOT NULL, file_path VARCHAR(255) NULL,
  sheet_name VARCHAR(120) NULL, table_name VARCHAR(64) NULL,   -- ds_{id}, set by the engine
  row_count INT UNSIGNED DEFAULT 0, col_count INT UNSIGNED DEFAULT 0,
  status ENUM('uploaded','ingesting','ready','failed') DEFAULT 'uploaded',
  health_score TINYINT UNSIGNED NULL, health_issues JSON NULL, error TEXT NULL,
  created_at TIMESTAMP NULL, updated_at TIMESTAMP NULL,
  INDEX (user_id), INDEX (status),
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE);

CREATE TABLE dataset_columns (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  dataset_id BIGINT UNSIGNED NOT NULL, position INT UNSIGNED NOT NULL,
  name VARCHAR(190) NOT NULL, original_name VARCHAR(190) NOT NULL,
  dtype VARCHAR(30) NOT NULL,                -- int, float, text, date, bool
  semantic_type VARCHAR(30) NULL,            -- id, money, category, free_text, date, geo, pii
  missing_pct DECIMAL(5,2) DEFAULT 0, n_unique INT UNSIGNED DEFAULT 0,
  stats JSON NULL, issues JSON NULL,
  created_at TIMESTAMP NULL, updated_at TIMESTAMP NULL,
  INDEX (dataset_id), FOREIGN KEY (dataset_id) REFERENCES datasets(id) ON DELETE CASCADE);

-- ADR 001. Created in M03; FK on dataset_id added in M04 (datasets does not exist yet).
-- type is VARCHAR (values enforced by PHP JobType / Python JobType enums; 'noop' local/testing only).
CREATE TABLE analysis_jobs (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  user_id BIGINT UNSIGNED NOT NULL, dataset_id BIGINT UNSIGNED NULL,
  type VARCHAR(20) NOT NULL,                 -- ingest, analyze, export, noop
  question TEXT NULL, payload JSON NULL,     -- payload {"v":1,...}, immutable after insert
  status ENUM('queued','running','awaiting_approval','done','failed','cancelled')
    NOT NULL DEFAULT 'queued',
  progress TINYINT UNSIGNED NOT NULL DEFAULT 0, current_step VARCHAR(60) NULL,
  attempts TINYINT UNSIGNED NOT NULL DEFAULT 0,
  locked_by VARCHAR(60) NULL, locked_at TIMESTAMP NULL,   -- lease, refreshed by heartbeat
  started_at TIMESTAMP NULL, finished_at TIMESTAMP NULL,
  error_code VARCHAR(40) NULL, error VARCHAR(500) NULL,   -- user-safe text only
  created_at TIMESTAMP NULL, updated_at TIMESTAMP NULL,
  INDEX (status, locked_at), INDEX (user_id, id), INDEX (dataset_id),
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE);

CREATE TABLE analysis_plans (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  job_id BIGINT UNSIGNED NOT NULL, goal VARCHAR(40) NOT NULL,
  target_column VARCHAR(190) NULL, params JSON NULL,
  user_method VARCHAR(60) NULL, chosen_method VARCHAR(60) NOT NULL,
  verdict ENUM('suitable','caveats','not_suitable') NULL, reason TEXT NOT NULL,
  steps JSON NOT NULL, approved_at TIMESTAMP NULL,
  created_at TIMESTAMP NULL, updated_at TIMESTAMP NULL, INDEX (job_id));

CREATE TABLE cleaning_logs (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  job_id BIGINT UNSIGNED NOT NULL, step_no INT UNSIGNED NOT NULL,
  action VARCHAR(60) NOT NULL, column_name VARCHAR(190) NULL,
  rows_affected INT UNSIGNED DEFAULT 0, detail TEXT NULL,
  created_at TIMESTAMP NULL, updated_at TIMESTAMP NULL, INDEX (job_id));

CREATE TABLE analysis_results (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  job_id BIGINT UNSIGNED NOT NULL, method VARCHAR(60) NOT NULL,
  tables JSON NULL, metrics JSON NULL, assumptions JSON NULL, warnings JSON NULL,
  code TEXT NULL,                              -- SQL / Python shown under "How we did it"
  created_at TIMESTAMP NULL, updated_at TIMESTAMP NULL, INDEX (job_id));

CREATE TABLE charts (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  job_id BIGINT UNSIGNED NOT NULL, chart_type VARCHAR(30) NOT NULL,
  title VARCHAR(190) NOT NULL, spec JSON NOT NULL, position INT UNSIGNED DEFAULT 0,
  created_at TIMESTAMP NULL, updated_at TIMESTAMP NULL, INDEX (job_id));

CREATE TABLE reports (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  job_id BIGINT UNSIGNED NOT NULL, summary TEXT NOT NULL, body JSON NOT NULL,
  caveats JSON NULL, follow_ups JSON NULL, grounding_passed BOOLEAN DEFAULT FALSE,
  answered_by VARCHAR(300) NULL,               -- "AI analyst · model" or "Built-in rules (...)"
  pdf_path VARCHAR(255) NULL, xlsx_path VARCHAR(255) NULL,
  created_at TIMESTAMP NULL, updated_at TIMESTAMP NULL, INDEX (job_id));

CREATE TABLE data_quality_recommendations (  -- M24: engine writes; PHP records the decision only
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  dataset_id BIGINT UNSIGNED NOT NULL,         -- FK datasets, cascade
  check_key VARCHAR(220) NOT NULL,             -- e.g. missing:age; stable across re-checks
  issue_type VARCHAR(30) NOT NULL, column_name VARCHAR(190) NULL,
  severity ENUM('high','medium','low') NOT NULL,
  title VARCHAR(190) NOT NULL, explanation TEXT NOT NULL,
  evidence JSON NOT NULL,                      -- {count, pct, rows, estimated}, code-computed
  options JSON NOT NULL,                       -- [{key, label, action, params}], server-generated
  suggested_option VARCHAR(40) NULL, chosen_option VARCHAR(40) NULL,
  worded_by VARCHAR(20) NOT NULL DEFAULT 'rules',  -- rules | ai
  status ENUM('pending','applied','dismissed') NOT NULL DEFAULT 'pending',
  decided_at TIMESTAMP NULL, decided_by BIGINT UNSIGNED NULL,  -- FK users, null on delete
  created_at TIMESTAMP NULL, updated_at TIMESTAMP NULL,
  UNIQUE (dataset_id, check_key), INDEX (dataset_id, status));

CREATE TABLE user_llm_settings (             -- Settings page: the analyst brain per user
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  user_id BIGINT UNSIGNED NOT NULL UNIQUE, enabled BOOLEAN DEFAULT TRUE,
  provider VARCHAR(20) NOT NULL, model VARCHAR(120) NOT NULL, base_url VARCHAR(255) NULL,
  api_key_encrypted TEXT NULL,                 -- AES-256-GCM, LLM_SETTINGS_KEY, AAD user:{id}
  key_hint VARCHAR(8) NULL,                    -- last 4 chars, for display
  created_at TIMESTAMP NULL, updated_at TIMESTAMP NULL);

CREATE TABLE knowledge_chunks (               -- RAG (Phase 4)
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  user_id BIGINT UNSIGNED NULL,                -- NULL = global method knowledge
  kind ENUM('method','glossary','column_doc','past_analysis','user_doc') NOT NULL,
  title VARCHAR(190) NOT NULL, content TEXT NOT NULL, embedding JSON NULL,
  created_at TIMESTAMP NULL, updated_at TIMESTAMP NULL, INDEX (user_id, kind));
