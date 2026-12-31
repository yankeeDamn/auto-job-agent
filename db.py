"""SQLite-by-default persistence with optional PostgreSQL for durable hosted storage.

Set DATABASE_URL to a PostgreSQL connection string (for example, a free-tier Neon
connection string) to keep job and application history outside the app's ephemeral disk.
Without DATABASE_URL the app continues to use local SQLite as before.
"""
import json
import os
import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from profile_config import get_setting

DB_PATH = Path(os.getenv("JOB_DB_PATH", str(Path(__file__).with_name("jobs.db"))))


def _database_url() -> str:
    value = get_setting("DATABASE_URL").strip()
    return value.replace("postgres://", "postgresql://", 1) if value.startswith("postgres://") else value


class _PostgresConnection:
    """Small DB-API adapter so existing SQL can keep its SQLite-style placeholders."""
    def __init__(self, connection: Any):
        self._connection = connection

    @staticmethod
    def _sql(query: str) -> str:
        return query.replace("?", "%s")

    def execute(self, query: str, params: Any = ()):
        return self._connection.execute(self._sql(query), params)

    def executemany(self, query: str, rows: Any):
        cursor = self._connection.cursor()
        cursor.executemany(self._sql(query), rows)
        return cursor

    def commit(self) -> None:
        self._connection.commit()

    def rollback(self) -> None:
        self._connection.rollback()

    def close(self) -> None:
        self._connection.close()


def _uses_postgres(db_path: str | Path) -> bool:
    # Explicit database paths are used by tests and local migrations; hosted default
    # storage can be switched to PostgreSQL by setting DATABASE_URL in app Secrets.
    return Path(db_path) == DB_PATH and bool(_database_url())


def _open(db_path: str | Path = DB_PATH):
    if _uses_postgres(db_path):
        try:
            import psycopg
            from psycopg.rows import dict_row
        except ImportError as exc:
            raise RuntimeError("PostgreSQL storage requires psycopg[binary]. Install requirements.txt.") from exc
        return _PostgresConnection(psycopg.connect(_database_url(), row_factory=dict_row))
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(db_path, check_same_thread=False)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


@contextmanager
def _connect(db_path: str | Path = DB_PATH) -> Iterator[Any]:
    connection = _open(db_path)
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize_db(db_path: str | Path = DB_PATH) -> None:
    with _connect(db_path) as connection:
        if _uses_postgres(db_path):
            statements = [
                """CREATE TABLE IF NOT EXISTS jobs (
                    id BIGSERIAL PRIMARY KEY, job_url TEXT UNIQUE, title TEXT, company TEXT,
                    location TEXT, source TEXT, match_score INTEGER, reasoning TEXT,
                    recruiter_email TEXT, cover_note TEXT, recruiter_email_subject TEXT,
                    recruiter_email_body TEXT, status TEXT DEFAULT 'NEW',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    description TEXT NOT NULL DEFAULT '', date_posted TEXT NOT NULL DEFAULT '',
                    raw_json TEXT NOT NULL DEFAULT '{}'
                )""",
                """CREATE TABLE IF NOT EXISTS applications (
                    id BIGSERIAL PRIMARY KEY, job_id BIGINT NOT NULL REFERENCES jobs(id),
                    status TEXT NOT NULL, notes TEXT NOT NULL DEFAULT '',
                    email_to TEXT NOT NULL DEFAULT '', created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )""",
                "ALTER TABLE jobs ADD COLUMN IF NOT EXISTS description TEXT NOT NULL DEFAULT ''",
                "ALTER TABLE jobs ADD COLUMN IF NOT EXISTS date_posted TEXT NOT NULL DEFAULT ''",
                "ALTER TABLE jobs ADD COLUMN IF NOT EXISTS raw_json TEXT NOT NULL DEFAULT '{}'",
                "CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status)",
                "CREATE INDEX IF NOT EXISTS idx_applications_job_id ON applications(job_id)",
            ]
            for statement in statements:
                connection.execute(statement)
        else:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS jobs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_url TEXT UNIQUE, title TEXT, company TEXT, location TEXT, source TEXT,
                    match_score INTEGER, reasoning TEXT, recruiter_email TEXT, cover_note TEXT,
                    recruiter_email_subject TEXT, recruiter_email_body TEXT,
                    status TEXT DEFAULT 'NEW', created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    description TEXT NOT NULL DEFAULT '', date_posted TEXT NOT NULL DEFAULT '',
                    raw_json TEXT NOT NULL DEFAULT '{}'
                );
                CREATE TABLE IF NOT EXISTS applications (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_id INTEGER NOT NULL REFERENCES jobs(id), status TEXT NOT NULL,
                    notes TEXT NOT NULL DEFAULT '', email_to TEXT NOT NULL DEFAULT '',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
                CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status);
                CREATE INDEX IF NOT EXISTS idx_applications_job_id ON applications(job_id);
                """
            )


def init_db(db_path: str | Path = DB_PATH) -> None:
    """Compatibility alias for callers using the conventional init_db name."""
    initialize_db(db_path)


def get_conn(db_path: str | Path = DB_PATH):
    """Return a configured connection; PostgreSQL is used for hosted default storage."""
    return _open(db_path)


def storage_backend() -> str:
    """Describe the configured storage without exposing connection details."""
    return "PostgreSQL (persistent database)" if _database_url() else "SQLite (local filesystem)"


def save_jobs(jobs: list[dict[str, Any]], db_path: str | Path = DB_PATH) -> int:
    """Insert or refresh scraped jobs; return the number of input rows processed."""
    initialize_db(db_path)
    rows = [
        (
            str(job.get("job_url") or "").strip() or None,
            str(job.get("title") or "Untitled"), str(job.get("company") or ""),
            str(job.get("location") or ""), str(job.get("site") or job.get("source") or ""),
            int(job.get("score") or job.get("match_score") or 0), str(job.get("reasoning") or ""),
            str(job.get("recruiter_email") or ""), str(job.get("cover_note") or ""),
            str(job.get("recruiter_email_subject") or ""), str(job.get("recruiter_email_body") or ""),
            str(job.get("status") or "NEW").upper(), str(job.get("description") or ""),
            str(job.get("date_posted") or ""), json.dumps(job.get("raw", {}), ensure_ascii=False, default=str),
        ) for job in jobs
    ]
    with _connect(db_path) as connection:
        connection.executemany(
            """INSERT INTO jobs
            (job_url, title, company, location, source, match_score, reasoning, recruiter_email,
             cover_note, recruiter_email_subject, recruiter_email_body, status, description, date_posted, raw_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(job_url) DO UPDATE SET
                title=excluded.title, company=excluded.company, location=excluded.location,
                source=excluded.source, match_score=excluded.match_score, reasoning=excluded.reasoning,
                description=excluded.description, date_posted=excluded.date_posted, raw_json=excluded.raw_json""",
            rows,
        )
    return len(rows)


def list_jobs(db_path: str | Path = DB_PATH) -> list[dict[str, Any]]:
    initialize_db(db_path)
    with _connect(db_path) as connection:
        rows = connection.execute("SELECT * FROM jobs ORDER BY match_score DESC, created_at DESC").fetchall()
    jobs = []
    for row in rows:
        job = dict(row)
        job["score"] = job["match_score"]
        job["site"] = job["source"]
        jobs.append(job)
    return jobs


def save_job_draft(job_id: int, cover_note: str, recruiter_email: str, email_subject: str,
                   email_body: str, db_path: str | Path = DB_PATH) -> None:
    initialize_db(db_path)
    with _connect(db_path) as connection:
        cursor = connection.execute(
            """UPDATE jobs SET cover_note = ?, recruiter_email = ?,
               recruiter_email_subject = ?, recruiter_email_body = ? WHERE id = ?""",
            (cover_note, recruiter_email, email_subject, email_body, job_id),
        )
        if cursor.rowcount != 1:
            raise ValueError(f"Job {job_id} not found.")


def record_application(job_id: int, status: str, notes: str = "", email_to: str = "",
                       db_path: str | Path = DB_PATH, email_subject: str = "",
                       email_body: str = "") -> None:
    initialize_db(db_path)
    normalized_status = status.strip().upper()
    with _connect(db_path) as connection:
        connection.execute(
            "INSERT INTO applications (job_id, status, notes, email_to) VALUES (?, ?, ?, ?)",
            (job_id, normalized_status, notes, email_to),
        )
        if normalized_status == "EMAILED":
            cursor = connection.execute(
                """UPDATE jobs SET
                    status = CASE WHEN status IN ('INTERVIEW', 'OFFER', 'REJECTED')
                        THEN status ELSE ? END,
                    recruiter_email = ?, recruiter_email_subject = ?, recruiter_email_body = ?
                    WHERE id = ?""",
                (normalized_status, email_to, email_subject, email_body, job_id),
            )
        else:
            cursor = connection.execute("UPDATE jobs SET status = ? WHERE id = ?", (normalized_status, job_id))
        if cursor.rowcount != 1:
            raise RuntimeError("Could not record application activity.")


def add_activity(job_id: int, status: str, notes: str = "", db_path: str | Path = DB_PATH) -> None:
    """Log an event without changing the job's current status."""
    initialize_db(db_path)
    with _connect(db_path) as connection:
        connection.execute(
            "INSERT INTO applications (job_id, status, notes) VALUES (?, ?, ?)",
            (job_id, status.strip().upper(), notes),
        )


def list_applications(db_path: str | Path = DB_PATH) -> list[dict[str, Any]]:
    initialize_db(db_path)
    with _connect(db_path) as connection:
        rows = connection.execute(
            """SELECT a.*, j.title, j.company FROM applications AS a
               JOIN jobs AS j ON j.id = a.job_id ORDER BY a.created_at DESC, a.id DESC"""
        ).fetchall()
    return [dict(row) for row in rows]

