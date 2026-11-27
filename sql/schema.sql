-- Campus Copilot starter schema (PostgreSQL)
-- Apply with: psql "$DATABASE_URL" -f sql/schema.sql
CREATE TABLE IF NOT EXISTS app_users (
  id BIGINT PRIMARY KEY,
  username TEXT NOT NULL UNIQUE,
  password_hash TEXT,
  full_name TEXT NOT NULL,
  branch TEXT,
  semester INTEGER CHECK (semester > 0),
  attendance_threshold NUMERIC(5,2) NOT NULL DEFAULT 75 CHECK (attendance_threshold BETWEEN 0 AND 100),
  account_status TEXT NOT NULL DEFAULT 'setup_required'
);
CREATE TABLE IF NOT EXISTS subjects (
  id BIGINT PRIMARY KEY,
  code TEXT NOT NULL UNIQUE,
  name TEXT NOT NULL,
  color TEXT
);
CREATE TABLE IF NOT EXISTS attendance_summary (
  id BIGINT PRIMARY KEY,
  user_id BIGINT NOT NULL REFERENCES app_users(id) ON DELETE CASCADE,
  subject_id BIGINT NOT NULL REFERENCES subjects(id),
  attended INTEGER NOT NULL CHECK (attended >= 0),
  total INTEGER NOT NULL CHECK (total >= 0 AND attended <= total),
  UNIQUE(user_id, subject_id)
);
CREATE TABLE IF NOT EXISTS attendance_records (
  id BIGINT PRIMARY KEY,
  user_id BIGINT NOT NULL REFERENCES app_users(id) ON DELETE CASCADE,
  subject_id BIGINT NOT NULL REFERENCES subjects(id),
  class_date DATE NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('present','absent','excused')),
  UNIQUE(user_id, subject_id, class_date)
);
CREATE TABLE IF NOT EXISTS assignments (
  id BIGINT PRIMARY KEY,
  user_id BIGINT NOT NULL REFERENCES app_users(id) ON DELETE CASCADE,
  subject_id BIGINT NOT NULL REFERENCES subjects(id),
  title TEXT NOT NULL,
  due_date DATE,
  status TEXT NOT NULL CHECK (status IN ('pending','in_progress','submitted','completed','overdue')),
  source_doc TEXT
);
CREATE TABLE IF NOT EXISTS exams (
  id BIGINT PRIMARY KEY,
  user_id BIGINT NOT NULL REFERENCES app_users(id) ON DELETE CASCADE,
  subject_id BIGINT NOT NULL REFERENCES subjects(id),
  exam_date DATE,
  syllabus TEXT,
  status TEXT NOT NULL DEFAULT 'unverified',
  source_notice_id TEXT,
  supersedes_exam_date DATE
);
CREATE TABLE IF NOT EXISTS exam_notices (
  notice_id TEXT PRIMARY KEY,
  document_id BIGINT,
  document_name TEXT NOT NULL,
  published_at DATE,
  notice_type TEXT NOT NULL,
  status TEXT NOT NULL,
  exams_json JSONB NOT NULL,
  supersedes_json JSONB NOT NULL DEFAULT '[]'::jsonb
);
CREATE TABLE IF NOT EXISTS timetable (
  id BIGINT PRIMARY KEY,
  user_id BIGINT NOT NULL REFERENCES app_users(id) ON DELETE CASCADE,
  subject_id BIGINT NOT NULL REFERENCES subjects(id),
  day TEXT NOT NULL CHECK (day IN ('Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday')),
  start_time TIME NOT NULL,
  end_time TIME NOT NULL,
  room TEXT,
  CHECK (end_time > start_time)
);
CREATE TABLE IF NOT EXISTS events (
  id BIGINT PRIMARY KEY,
  title TEXT NOT NULL,
  event_date DATE NOT NULL,
  venue TEXT,
  category TEXT,
  description TEXT
);
CREATE TABLE IF NOT EXISTS reminders (
  id BIGINT PRIMARY KEY,
  user_id BIGINT NOT NULL REFERENCES app_users(id) ON DELETE CASCADE,
  reminder_text TEXT NOT NULL,
  remind_at TIMESTAMP NOT NULL,
  done BOOLEAN NOT NULL DEFAULT FALSE
);
CREATE TABLE IF NOT EXISTS alerts (
  id BIGINT PRIMARY KEY,
  user_id BIGINT NOT NULL REFERENCES app_users(id) ON DELETE CASCADE,
  type TEXT NOT NULL,
  message TEXT NOT NULL,
  seen BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMP NOT NULL
);
CREATE TABLE IF NOT EXISTS documents (
  id BIGINT PRIMARY KEY,
  name TEXT NOT NULL UNIQUE,
  doc_type TEXT,
  pages INTEGER NOT NULL CHECK (pages >= 0),
  chunks INTEGER NOT NULL DEFAULT 0 CHECK (chunks >= 0),
  uploaded_at DATE,
  processing_status TEXT
);
CREATE TABLE IF NOT EXISTS document_chunks (
  id BIGINT PRIMARY KEY,
  document_id BIGINT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  chunk_index INTEGER NOT NULL,
  page_number INTEGER NOT NULL CHECK (page_number > 0),
  text TEXT NOT NULL,
  embedding_status TEXT NOT NULL DEFAULT 'pending',
  UNIQUE(document_id, chunk_index)
);
CREATE TABLE IF NOT EXISTS notifications (
  id BIGINT PRIMARY KEY,
  user_id BIGINT NOT NULL REFERENCES app_users(id) ON DELETE CASCADE,
  type TEXT NOT NULL,
  title TEXT,
  message TEXT NOT NULL,
  scheduled_at TIMESTAMP,
  sent_at TIMESTAMP,
  read_at TIMESTAMP
);
CREATE TABLE IF NOT EXISTS study_plans (
  id BIGINT PRIMARY KEY,
  user_id BIGINT NOT NULL REFERENCES app_users(id) ON DELETE CASCADE,
  title TEXT NOT NULL,
  start_date DATE,
  end_date DATE,
  plan_json JSONB NOT NULL,
  created_at TIMESTAMP NOT NULL DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS user_preferences (
  user_id BIGINT PRIMARY KEY REFERENCES app_users(id) ON DELETE CASCADE,
  timezone TEXT NOT NULL DEFAULT 'Asia/Kolkata',
  reminder_enabled BOOLEAN NOT NULL DEFAULT TRUE,
  preferred_reminder_channel TEXT NOT NULL DEFAULT 'in_app'
);
CREATE TABLE IF NOT EXISTS audit_logs (
  id BIGINT PRIMARY KEY,
  user_id BIGINT REFERENCES app_users(id) ON DELETE SET NULL,
  action TEXT NOT NULL,
  entity_type TEXT,
  entity_id TEXT,
  details_json JSONB,
  created_at TIMESTAMP NOT NULL DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS chat_messages (
  id BIGINT PRIMARY KEY,
  user_id BIGINT NOT NULL REFERENCES app_users(id) ON DELETE CASCADE,
  role TEXT NOT NULL CHECK (role IN ('user','assistant','system')),
  content TEXT NOT NULL,
  sources_json JSONB NOT NULL DEFAULT '[]'::jsonb,
  agent TEXT,
  feedback TEXT,
  created_at TIMESTAMP NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_attendance_user_subject ON attendance_summary(user_id, subject_id);
CREATE INDEX IF NOT EXISTS idx_attendance_records_date ON attendance_records(user_id, class_date);
CREATE INDEX IF NOT EXISTS idx_assignments_due ON assignments(user_id, due_date);
CREATE INDEX IF NOT EXISTS idx_exams_date ON exams(user_id, exam_date);
CREATE INDEX IF NOT EXISTS idx_timetable_day_time ON timetable(user_id, day, start_time);
CREATE INDEX IF NOT EXISTS idx_reminders_due ON reminders(user_id, remind_at);
CREATE INDEX IF NOT EXISTS idx_chunks_document ON document_chunks(document_id, page_number);
