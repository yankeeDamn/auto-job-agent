"""SQLite persistence for job listings and application activity."""

import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator


DB_PATH = Path(os.getenv("JOB_DB_PATH", str(Path(__file__).with_name("jobs.db"))))


@contextmanager
def _connect(db_path: str | Path = DB_PATH) -> Iterator[sqlite3.Connection]:
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(db_path, check_same_thread=False)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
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
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_url TEXT UNIQUE,
                title TEXT,
                company TEXT,
                location TEXT,
                source TEXT,
                match_score INTEGER,
                reasoning TEXT,
                recruiter_email TEXT,
                cover_note TEXT,
                recruiter_email_subject TEXT,
                recruiter_email_body TEXT,
                status TEXT DEFAULT 'NEW',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                description TEXT NOT NULL DEFAULT '',
                date_posted TEXT NOT NULL DEFAULT '',
                raw_json TEXT NOT NULL DEFAULT '{}'
            );
            CREATE TABLE IF NOT EXISTS applications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id INTEGER NOT NULL REFERENCES jobs(id),
                status TEXT NOT NULL,
                notes TEXT NOT NULL DEFAULT '',
                email_to TEXT NOT NULL DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """
        )


def init_db(db_path: str | Path = DB_PATH) -> None:
    """Compatibility alias for callers using the conventional init_db name."""
    initialize_db(db_path)


def get_conn(db_path: str | Path = DB_PATH) -> sqlite3.Connection:
    """Return a configured SQLite connection for direct database operations."""
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(db_path, check_same_thread=False)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def save_jobs(jobs: list[dict[str, Any]], db_path: str | Path = DB_PATH) -> int:
    """Insert or refresh scraped jobs; return the number of input rows processed."""
    initialize_db(db_path)
    rows = []
    for job in jobs:
        rows.append(
            (
                str(job.get("job_url") or "").strip() or None,
                str(job.get("title") or "Untitled"),
                str(job.get("company") or ""),
                str(job.get("location") or ""),
                str(job.get("site") or job.get("source") or ""),
                int(job.get("score") or job.get("match_score") or 0),
                str(job.get("reasoning") or ""),
                str(job.get("recruiter_email") or ""),
                str(job.get("cover_note") or ""),
                str(job.get("recruiter_email_subject") or ""),
                str(job.get("recruiter_email_body") or ""),
                str(job.get("status") or "NEW").upper(),
                str(job.get("description") or ""),
                str(job.get("date_posted") or ""),
                json.dumps(job.get("raw", {}), ensure_ascii=False, default=str),
            )
        )
    with _connect(db_path) as connection:
        connection.executemany(
            """
            INSERT INTO jobs
                (job_url, title, company, location, source, match_score,
                 reasoning, recruiter_email, cover_note, recruiter_email_subject,
                 recruiter_email_body, status, description, date_posted, raw_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(job_url) DO UPDATE SET
                title=excluded.title, company=excluded.company,
                location=excluded.location, source=excluded.source,
                match_score=excluded.match_score, reasoning=excluded.reasoning,
                description=excluded.description, date_posted=excluded.date_posted,
                raw_json=excluded.raw_json
            """,
            rows,
        )
    return len(rows)


def list_jobs(db_path: str | Path = DB_PATH) -> list[dict[str, Any]]:
    initialize_db(db_path)
    with _connect(db_path) as connection:
        rows = connection.execute(
            "SELECT * FROM jobs ORDER BY match_score DESC, created_at DESC"
        ).fetchall()
    jobs = []
    for row in rows:
        job = dict(row)
        job["score"] = job["match_score"]
        job["site"] = job["source"]
        jobs.append(job)
    return jobs


def save_job_draft(
    job_id: int,
    cover_note: str,
    recruiter_email: str,
    email_subject: str,
    email_body: str,
    db_path: str | Path = DB_PATH,
) -> None:
    initialize_db(db_path)
    with _connect(db_path) as connection:
        cursor = connection.execute(
            """
            UPDATE jobs SET cover_note = ?, recruiter_email = ?,
                recruiter_email_subject = ?, recruiter_email_body = ?
            WHERE id = ?
            """,
            (cover_note, recruiter_email, email_subject, email_body, job_id),
        )
        if cursor.rowcount != 1:
            raise ValueError(f"Job {job_id} not found.")


def record_application(
    job_id: int,
    status: str,
    notes: str = "",
    email_to: str = "",
    db_path: str | Path = DB_PATH,
    email_subject: str = "",
    email_body: str = "",
) -> None:
    initialize_db(db_path)
    normalized_status = status.strip().upper()
    with _connect(db_path) as connection:
        connection.execute(
            """
            INSERT INTO applications (job_id, status, notes, email_to)
            VALUES (?, ?, ?, ?)
            """,
            (job_id, normalized_status, notes, email_to),
        )
        if normalized_status == "EMAILED":
            cursor = connection.execute(
                """
                UPDATE jobs SET
                    status = CASE WHEN status IN ('INTERVIEW', 'OFFER', 'REJECTED')
                        THEN status ELSE ? END,
                    recruiter_email = ?,
                    recruiter_email_subject = ?, recruiter_email_body = ?
                WHERE id = ?
                """,
                (normalized_status, email_to, email_subject, email_body, job_id),
            )
        else:
            cursor = connection.execute(
                "UPDATE jobs SET status = ? WHERE id = ?",
                (normalized_status, job_id),
            )
        if cursor.rowcount != 1:
            raise RuntimeError("Could not record application activity.")


def add_activity(
    job_id: int, status: str, notes: str = "", db_path: str | Path = DB_PATH
) -> None:
    """Log something that happened without changing the job's status."""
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
            """
            SELECT a.*, j.title, j.company
            FROM applications AS a
            JOIN jobs AS j ON j.id = a.job_id
            ORDER BY a.created_at DESC, a.id DESC
            """
        ).fetchall()
    return [dict(row) for row in rows]
