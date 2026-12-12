PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS institutions (
  id            TEXT PRIMARY KEY,
  aicte_code    TEXT UNIQUE NOT NULL,
  name          TEXT NOT NULL,
  state         TEXT NOT NULL,
  region        TEXT NOT NULL,
  institution_type TEXT,
  created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS users (
  id            TEXT PRIMARY KEY,
  email         TEXT UNIQUE NOT NULL,
  name          TEXT NOT NULL,
  role          TEXT NOT NULL CHECK (role IN ('institution','officer','director')),
  institution_id TEXT REFERENCES institutions(id),
  pw_hash       TEXT NOT NULL,
  created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS programs (
  id            TEXT PRIMARY KEY,
  institution_id TEXT NOT NULL REFERENCES institutions(id),
  academic_year TEXT NOT NULL,
  name          TEXT NOT NULL,
  level         TEXT,
  approved_intake INTEGER NOT NULL CHECK (approved_intake >= 0),
  supernumerary_seats INTEGER NOT NULL DEFAULT 0 CHECK (supernumerary_seats >= 0),
  UNIQUE (institution_id, academic_year, name)
);

CREATE TABLE IF NOT EXISTS batches (
  id            TEXT PRIMARY KEY,
  institution_id TEXT NOT NULL REFERENCES institutions(id),
  academic_year TEXT NOT NULL,
  version       INTEGER NOT NULL DEFAULT 1,
  filename      TEXT NOT NULL,
  storage_path  TEXT NOT NULL,
  row_count     INTEGER,
  state         TEXT NOT NULL CHECK (state IN ('uploaded','file_rejected','validating','validated','complete')),
  progress_pct  INTEGER NOT NULL DEFAULT 0,
  uploaded_by   TEXT REFERENCES users(id),
  uploaded_at   TEXT NOT NULL DEFAULT (datetime('now')),
  finished_at   TEXT,
  UNIQUE (institution_id, academic_year, version)
);

CREATE TABLE IF NOT EXISTS students (
  id            TEXT PRIMARY KEY,
  batch_id      TEXT NOT NULL REFERENCES batches(id),
  institution_id TEXT NOT NULL REFERENCES institutions(id),
  program_id    TEXT NOT NULL REFERENCES programs(id),
  row_number    INTEGER NOT NULL DEFAULT 1,
  apaar_hmac    TEXT,
  apaar_last4   TEXT,
  full_name     TEXT NOT NULL,
  birth_year    INTEGER,
  category      TEXT,
  quota_type    TEXT NOT NULL DEFAULT 'general' CHECK (quota_type IN ('general','tfw','ews','nri','management')),
  admission_date TEXT NOT NULL,
  status        TEXT NOT NULL CHECK (status IN (
                  'valid','provisional','exception_duplicate','exception_over_limit',
                  'exception_invalid','exception_expired','cleared_by_officer','withdrawn')),
  reason_code   TEXT,
  provisional_expires_on TEXT,
  superseded    INTEGER NOT NULL DEFAULT 0,
  created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_students_hmac ON students (apaar_hmac) WHERE superseded = 0 AND apaar_hmac IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_students_program ON students (program_id, admission_date, row_number);
CREATE INDEX IF NOT EXISTS idx_students_inst_status ON students (institution_id, status);
CREATE INDEX IF NOT EXISTS idx_students_prov_collision ON students (institution_id, full_name, birth_year) WHERE superseded = 0;

CREATE TABLE IF NOT EXISTS validation_results (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  student_id    TEXT NOT NULL REFERENCES students(id) ON DELETE CASCADE,
  rule_code     TEXT NOT NULL,
  outcome       TEXT NOT NULL CHECK (outcome IN ('pass','fail','not_checked')),
  detail        TEXT
);

CREATE INDEX IF NOT EXISTS idx_vr_student ON validation_results (student_id);

CREATE TABLE IF NOT EXISTS duplicate_links (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  student_id    TEXT NOT NULL REFERENCES students(id) ON DELETE CASCADE,
  other_student_id TEXT NOT NULL REFERENCES students(id),
  kind          TEXT NOT NULL CHECK (kind IN ('same_file','other_institution')),
  created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS cases (
  id            TEXT PRIMARY KEY,
  student_id    TEXT NOT NULL REFERENCES students(id),
  case_type     TEXT NOT NULL,
  state         TEXT NOT NULL CHECK (state IN ('open','institution_action_requested','accepted','escalated','closed','superseded')),
  reference_no  TEXT UNIQUE NOT NULL,
  opened_at     TEXT NOT NULL DEFAULT (datetime('now')),
  closed_at     TEXT
);

CREATE INDEX IF NOT EXISTS idx_cases_state ON cases (state, case_type);

CREATE TABLE IF NOT EXISTS case_decisions (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  case_id       TEXT NOT NULL REFERENCES cases(id),
  officer_id    TEXT NOT NULL REFERENCES users(id),
  decision      TEXT NOT NULL CHECK (decision IN ('accept','ask_institution','escalate')),
  note          TEXT,
  decided_at    TEXT NOT NULL DEFAULT (datetime('now')),
  CHECK (decision <> 'accept' OR (note IS NOT NULL AND length(trim(note, ' ' || char(9) || char(10) || char(13))) > 0))
);

CREATE TABLE IF NOT EXISTS rules (
  code          TEXT PRIMARY KEY,
  rule_type     TEXT NOT NULL,
  params        TEXT NOT NULL,
  source_ref    TEXT,
  verified      INTEGER NOT NULL DEFAULT 0,
  active        INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS message_catalog (
  reason_code   TEXT PRIMARY KEY,
  lang          TEXT NOT NULL DEFAULT 'en',
  message       TEXT NOT NULL,
  what_to_do    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_log (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  actor_id      TEXT,
  action        TEXT NOT NULL,
  entity        TEXT NOT NULL,
  entity_id     TEXT,
  detail        TEXT,
  created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Structural Director Aggregate Views (Guarantees Zero Direct Student PII Exposure)
CREATE VIEW IF NOT EXISTS v_director_overview AS
SELECT
  COUNT(*) AS total_admitted,
  SUM(CASE WHEN status IN ('valid', 'cleared_by_officer') THEN 1 ELSE 0 END) AS valid_count,
  SUM(CASE WHEN status LIKE 'exception_%' THEN 1 ELSE 0 END) AS exception_count,
  SUM(CASE WHEN status = 'provisional' THEN 1 ELSE 0 END) AS provisional_count,
  SUM(CASE WHEN reason_code = 'over_limit' THEN 1 ELSE 0 END) AS over_limit_count,
  SUM(CASE WHEN reason_code = 'quota_over_limit' THEN 1 ELSE 0 END) AS quota_over_limit_count,
  SUM(CASE WHEN reason_code IN ('duplicate_same_file', 'duplicate_other_college') THEN 1 ELSE 0 END) AS duplicate_count,
  SUM(CASE WHEN reason_code = 'id_invalid' THEN 1 ELSE 0 END) AS invalid_id_count,
  SUM(CASE WHEN reason_code = 'could_not_check' THEN 1 ELSE 0 END) AS could_not_check_count
FROM students
WHERE superseded = 0;

CREATE VIEW IF NOT EXISTS v_director_by_state AS
SELECT
  i.state,
  COUNT(DISTINCT i.id) AS institution_count,
  COUNT(s.id) AS total_admitted,
  SUM(CASE WHEN s.status IN ('valid', 'cleared_by_officer') THEN 1 ELSE 0 END) AS valid_count,
  SUM(CASE WHEN s.status LIKE 'exception_%' THEN 1 ELSE 0 END) AS exception_count
FROM institutions i
LEFT JOIN students s ON s.institution_id = i.id AND s.superseded = 0
GROUP BY i.state;
