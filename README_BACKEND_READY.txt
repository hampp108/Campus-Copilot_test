CAMPUS COPILOT — BACKEND-READY SAMPLE DATA PACKAGE
====================================================

IMPORTANT
---------
This package contains fictional demonstration data, not verified real college records.
It prepares the data layer for backend development; it is NOT a complete backend application
and does not prove that any existing backend code runs.

FOLDER GUIDE
------------
json/                 JSON seed data for APIs/import scripts
csv/                  CSV exports of the same datasets
sample_documents/     Cleaned demo PDFs (institution header removed)
sql/schema.sql        PostgreSQL starter schema, foreign keys, checks and indexes
json/document_chunks.json
                      Extracted text chunks with document/page provenance
json/exam_notices.json
                      Original and revised exam notice history
json/attendance_records.json
                      Empty class-level ledger template; no dates were invented
json/data_gaps.json   Remaining work and source-data limitations

KEY CORRECTIONS MADE
--------------------
1. Updated all five PDF metadata page counts to the actual one page per PDF.
2. Regenerated document text chunks from the PDFs; embeddings remain pending.
3. Resolved the DBMS date in exams.json to 12 Dec 2026 from revised notice EX-118
   (published 25 Nov 2026), preserving the initial 10 Dec date in exam_notices.json.
4. Marked exam rows without supporting timetable evidence as unverified.
5. Removed the plaintext demo password. password_hash is null and account_status is
   setup_required; implement registration/password hashing before login.
6. Added empty starter collections for notifications, study plans and audit logs,
   plus a sample user_preferences record.
7. Added class-level attendance schema but left records empty because source data only
   contained aggregate attended/total counts.
8. Removed the fictional institution header from the sample PDFs.

IMPORT ORDER
------------
1. Create a PostgreSQL database.
2. Apply sql/schema.sql.
3. Import JSON/CSV seed data in dependency order:
   app_users -> subjects -> attendance_summary -> documents -> document_chunks ->
   assignments/exams/exam_notices/timetable/events/reminders/alerts/chat_messages ->
   notifications/study_plans/user_preferences/audit_logs.
4. Keep attendance_records empty until actual dated attendance records are available.
5. Generate embeddings for document_chunks and store vectors in a vector database
   (e.g. pgvector or ChromaDB); embedding_status should then be updated.
6. Configure authentication, environment variables, API validation, logging and tests.

FIELD / DATA NOTES
------------------
- Original user account has no password. Create a secure password hash at signup or
  through an admin reset; never put plaintext credentials in seed files.
- exams.json has a status and source_notice_id. Treat unverified rows as needing admin
  review. Never present them as confirmed.
- exam_notices.json retains the initial and revised source records so the app can explain
  why DBMS moved from 10 Dec to 12 Dec.
- Attendance percentage can be calculated from attendance.json as attended / total * 100.
  For class-level history, import individual dated rows into attendance_records.
- CSV and JSON exports are generated from the same normalized records in this package.
- Nested arrays/objects in CSV are JSON-encoded strings.

RECOMMENDED BACKEND
-------------------
FastAPI + SQLAlchemy + Alembic + PostgreSQL.
For RAG: PyMuPDF or pypdf for extraction, chunking with provenance, embeddings from
your chosen embedding model, and pgvector or ChromaDB for retrieval.
Use Argon2id or bcrypt for password hashing, JWT/session authentication, role-based
authorization, and server-side input validation.

BEFORE REAL DEPLOYMENT
----------------------
Replace fictional data with authorized real data, verify all academic notices with the
latest official sources, add real class-wise attendance, set up authentication secrets,
and run integration tests against your backend. Do not use this demo package as production
student data.

AUTOMATED POSTGRES SEED LOADER
------------------------------
This package includes seed_postgres.py and requirements.txt.
After applying sql/schema.sql, run:
  pip install -r requirements.txt
  export DATABASE_URL='postgresql://user:password@localhost:5432/campus_copilot'
  python seed_postgres.py
The loader uses parameterized statements and upserts. It has been syntax-checked,
but a live database import has not been executed in this environment. Review the
schema and use a disposable development database for your first import.


TEST STATUS (AUTOMATED STATIC CHECKS)
-------------------------------------
The delivered archive has been checked for ZIP integrity; all JSON files parse;
all CSV files parse; all five PDFs open and report one page; the Python seed
loader compiles; required loader fields and sample foreign-key references were
checked. The seed loader covers the schema's sample collections, including
attendance_records, notifications, study_plans and audit_logs.

A live PostgreSQL integration test has NOT been run in this environment because
a PostgreSQL server/client and psycopg driver were not available. Run the steps
above on your machine to verify database connectivity and actual imports.
