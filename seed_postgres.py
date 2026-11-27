#!/usr/bin/env python3
"""Idempotent JSON-to-PostgreSQL seed loader for the Campus Copilot demo package.

Usage:
  pip install -r requirements.txt
  export DATABASE_URL='postgresql://user:password@localhost:5432/campus_copilot'
  python seed_postgres.py

Run sql/schema.sql before this script. The loader uses parameterized queries and
upserts by primary key / unique key. It never creates a password from plaintext.
"""
from __future__ import annotations
import json
import os
from pathlib import Path
import psycopg
from psycopg.types.json import Jsonb

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "json"


def load(name: str):
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))


def main() -> None:
    dsn = os.environ.get("DATABASE_URL")
    if not dsn:
        raise SystemExit("DATABASE_URL is required. Set it to your PostgreSQL connection string.")

    users = load("users")
    subjects = load("subjects")
    attendance = load("attendance")
    documents = load("documents")
    chunks = load("document_chunks")

    with psycopg.connect(dsn) as conn:
        with conn.cursor() as cur:
            for x in users:
                cur.execute("""INSERT INTO app_users
                    (id, username, password_hash, full_name, branch, semester, attendance_threshold, account_status)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
                    ON CONFLICT (id) DO UPDATE SET username=EXCLUDED.username,
                    full_name=EXCLUDED.full_name, branch=EXCLUDED.branch, semester=EXCLUDED.semester,
                    attendance_threshold=EXCLUDED.attendance_threshold, account_status=EXCLUDED.account_status""",
                    (x["id"], x["username"], x.get("password_hash"), x["name"], x.get("branch"),
                     x.get("semester"), x.get("attendance_threshold",75), x.get("account_status","setup_required")))

            for x in subjects:
                cur.execute("""INSERT INTO subjects (id,code,name,color) VALUES (%s,%s,%s,%s)
                    ON CONFLICT (id) DO UPDATE SET code=EXCLUDED.code,name=EXCLUDED.name,color=EXCLUDED.color""",
                    (x["id"],x["code"],x["name"],x.get("color")))

            for x in attendance:
                cur.execute("""INSERT INTO attendance_summary (id,user_id,subject_id,attended,total)
                    VALUES (%s,%s,%s,%s,%s) ON CONFLICT (id) DO UPDATE SET attended=EXCLUDED.attended,total=EXCLUDED.total""",
                    (x["id"],x["user_id"],x["subject_id"],x["attended"],x["total"]))

            for x in documents:
                cur.execute("""INSERT INTO documents (id,name,doc_type,pages,chunks,uploaded_at,processing_status)
                    VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (id) DO UPDATE SET
                    name=EXCLUDED.name,doc_type=EXCLUDED.doc_type,pages=EXCLUDED.pages,chunks=EXCLUDED.chunks,
                    uploaded_at=EXCLUDED.uploaded_at,processing_status=EXCLUDED.processing_status""",
                    (x["id"],x["name"],x.get("doc_type"),x["pages"],x.get("chunks",0),x.get("uploaded_at"),x.get("processing_status")))

            for x in chunks:
                cur.execute("""INSERT INTO document_chunks
                    (id,document_id,chunk_index,page_number,text,embedding_status)
                    VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT (id) DO UPDATE SET
                    text=EXCLUDED.text,embedding_status=EXCLUDED.embedding_status""",
                    (x["id"],x["document_id"],x["chunk_index"],x["page_number"],x["text"],x.get("embedding_status","pending")))

            for x in load("assignments"):
                cur.execute("""INSERT INTO assignments (id,user_id,subject_id,title,due_date,status,source_doc)
                    VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (id) DO UPDATE SET
                    title=EXCLUDED.title,due_date=EXCLUDED.due_date,status=EXCLUDED.status,source_doc=EXCLUDED.source_doc""",
                    (x["id"],x["user_id"],x["subject_id"],x["title"],x.get("due_date"),x["status"],x.get("source_doc")))

            for x in load("exams"):
                cur.execute("""INSERT INTO exams (id,user_id,subject_id,exam_date,syllabus,status,source_notice_id,supersedes_exam_date)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (id) DO UPDATE SET
                    exam_date=EXCLUDED.exam_date,status=EXCLUDED.status,source_notice_id=EXCLUDED.source_notice_id,
                    supersedes_exam_date=EXCLUDED.supersedes_exam_date""",
                    (x["id"],x["user_id"],x["subject_id"],x.get("exam_date"),x.get("syllabus"),x.get("status","unverified"),
                     x.get("source_notice_id"),x.get("supersedes_exam_date")))

            for x in load("exam_notices"):
                cur.execute("""INSERT INTO exam_notices
                    (notice_id,document_id,document_name,published_at,notice_type,status,exams_json,supersedes_json)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (notice_id) DO UPDATE SET
                    status=EXCLUDED.status,exams_json=EXCLUDED.exams_json,supersedes_json=EXCLUDED.supersedes_json""",
                    (x["notice_id"],x.get("document_id"),x["document_name"],x.get("published_at"),x["notice_type"],x["status"],
                     Jsonb(x.get("exams",[])),Jsonb(x.get("supersedes",[]))))

            for x in load("timetable"):
                cur.execute("""INSERT INTO timetable (id,user_id,subject_id,day,start_time,end_time,room)
                    VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (id) DO UPDATE SET
                    day=EXCLUDED.day,start_time=EXCLUDED.start_time,end_time=EXCLUDED.end_time,room=EXCLUDED.room""",
                    (x["id"],x["user_id"],x["subject_id"],x["day"],x["start_time"],x["end_time"],x.get("room")))

            for x in load("events"):
                cur.execute("""INSERT INTO events (id,title,event_date,venue,category,description)
                    VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT (id) DO UPDATE SET
                    title=EXCLUDED.title,event_date=EXCLUDED.event_date,venue=EXCLUDED.venue,
                    category=EXCLUDED.category,description=EXCLUDED.description""",
                    (x["id"],x["title"],x["date"],x.get("venue"),x.get("category"),x.get("description")))

            for x in load("reminders"):
                cur.execute("""INSERT INTO reminders (id,user_id,reminder_text,remind_at,done)
                    VALUES (%s,%s,%s,%s,%s) ON CONFLICT (id) DO UPDATE SET
                    reminder_text=EXCLUDED.reminder_text,remind_at=EXCLUDED.remind_at,done=EXCLUDED.done""",
                    (x["id"],x["user_id"],x["text"],x["remind_at"],bool(x.get("done",False))))

            for x in load("alerts"):
                cur.execute("""INSERT INTO alerts (id,user_id,type,message,seen,created_at)
                    VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT (id) DO UPDATE SET
                    type=EXCLUDED.type,message=EXCLUDED.message,seen=EXCLUDED.seen,created_at=EXCLUDED.created_at""",
                    (x["id"],x["user_id"],x["type"],x["message"],bool(x.get("seen",False)),x["created_at"]))

            for x in load("chat_messages"):
                sources = x.get("sources_json", "[]")
                if isinstance(sources,str): sources = json.loads(sources)
                cur.execute("""INSERT INTO chat_messages
                    (id,user_id,role,content,sources_json,agent,feedback,created_at)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (id) DO UPDATE SET
                    content=EXCLUDED.content,sources_json=EXCLUDED.sources_json,feedback=EXCLUDED.feedback""",
                    (x["id"],x["user_id"],x["role"],x["content"],Jsonb(sources),x.get("agent"),x.get("feedback"),x["created_at"]))

            for x in load("user_preferences"):
                cur.execute("""INSERT INTO user_preferences
                    (user_id,timezone,reminder_enabled,preferred_reminder_channel)
                    VALUES (%s,%s,%s,%s) ON CONFLICT (user_id) DO UPDATE SET
                    timezone=EXCLUDED.timezone,reminder_enabled=EXCLUDED.reminder_enabled,
                    preferred_reminder_channel=EXCLUDED.preferred_reminder_channel""",
                    (x["user_id"],x.get("timezone","Asia/Kolkata"),x.get("reminder_enabled",True),x.get("preferred_reminder_channel","in_app")))

            for x in load("attendance_records"):
                cur.execute("""INSERT INTO attendance_records
                    (id,user_id,subject_id,class_date,status)
                    VALUES (%s,%s,%s,%s,%s) ON CONFLICT (id) DO UPDATE SET
                    class_date=EXCLUDED.class_date,status=EXCLUDED.status""",
                    (x["id"],x["user_id"],x["subject_id"],x["class_date"],x["status"]))

            for x in load("notifications"):
                cur.execute("""INSERT INTO notifications
                    (id,user_id,type,title,message,scheduled_at,sent_at,read_at)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (id) DO UPDATE SET
                    type=EXCLUDED.type,title=EXCLUDED.title,message=EXCLUDED.message,
                    scheduled_at=EXCLUDED.scheduled_at,sent_at=EXCLUDED.sent_at,read_at=EXCLUDED.read_at""",
                    (x["id"],x["user_id"],x["type"],x.get("title"),x["message"],
                     x.get("scheduled_at"),x.get("sent_at"),x.get("read_at")))

            for x in load("study_plans"):
                cur.execute("""INSERT INTO study_plans
                    (id,user_id,title,start_date,end_date,plan_json,created_at)
                    VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (id) DO UPDATE SET
                    title=EXCLUDED.title,start_date=EXCLUDED.start_date,end_date=EXCLUDED.end_date,
                    plan_json=EXCLUDED.plan_json""",
                    (x["id"],x["user_id"],x["title"],x.get("start_date"),x.get("end_date"),
                     Jsonb(x.get("plan_json",{})),x.get("created_at")))

            for x in load("audit_logs"):
                cur.execute("""INSERT INTO audit_logs
                    (id,user_id,action,entity_type,entity_id,details_json,created_at)
                    VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (id) DO UPDATE SET
                    action=EXCLUDED.action,entity_type=EXCLUDED.entity_type,entity_id=EXCLUDED.entity_id,
                    details_json=EXCLUDED.details_json""",
                    (x["id"],x.get("user_id"),x["action"],x.get("entity_type"),x.get("entity_id"),
                     Jsonb(x.get("details_json",{})),x.get("created_at")))

    print("Seed import completed successfully.")

if __name__ == "__main__":
    main()
