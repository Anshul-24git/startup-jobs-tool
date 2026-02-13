import os
import sqlite3
from datetime import datetime, timezone

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  job_hash TEXT NOT NULL UNIQUE,
  company_name TEXT NOT NULL,
  role_title TEXT NOT NULL,
  role_url TEXT NOT NULL,
  location TEXT,
  posted_date TEXT,
  source TEXT NOT NULL,
  contact_title TEXT,
  first_seen_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_jobs_first_seen ON jobs(first_seen_at);

CREATE TABLE IF NOT EXISTS company_boards (
  company_name TEXT PRIMARY KEY,
  website TEXT,
  board_url TEXT,
  last_checked_at TEXT NOT NULL
);
"""


def get_conn(db_path: str) -> sqlite3.Connection:
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    conn.executescript(SCHEMA)
    return conn


def insert_jobs(conn: sqlite3.Connection, rows):
    now = datetime.now(timezone.utc).isoformat()
    inserted = []
    for row in rows:
        job_hash = row["job_hash"]
        try:
            conn.execute(
                """
                INSERT INTO jobs
                (job_hash, company_name, role_title, role_url, location, posted_date, source, contact_title, first_seen_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    job_hash,
                    row["company_name"],
                    row["role_title"],
                    row["role_url"],
                    row.get("location"),
                    row.get("posted_date"),
                    row["source"],
                    row.get("contact_title"),
                    now,
                ),
            )
            inserted.append(row)
        except sqlite3.IntegrityError:
            # duplicate job
            pass
    conn.commit()
    return inserted


def get_recent_jobs(conn: sqlite3.Connection, limit: int = 200, posted_after: str | None = None):
    cur = conn.execute(
        """
        SELECT company_name, role_title, role_url, location, posted_date, source, contact_title, first_seen_at
        FROM jobs
        WHERE (? IS NULL OR posted_date >= ?)
        ORDER BY posted_date DESC, first_seen_at DESC
        LIMIT ?
        """,
        (posted_after, posted_after, limit),
    )
    return cur.fetchall()


def delete_jobs_before(conn: sqlite3.Connection, posted_before: str):
    conn.execute("DELETE FROM jobs WHERE posted_date < ?", (posted_before,))
    conn.commit()


def get_company_board(conn: sqlite3.Connection, company_name: str):
    cur = conn.execute(
        "SELECT board_url, last_checked_at FROM company_boards WHERE company_name = ?",
        (company_name,),
    )
    return cur.fetchone()


def upsert_company_board(conn: sqlite3.Connection, company_name: str, website: str, board_url: str, last_checked_at: str):
    conn.execute(
        """
        INSERT INTO company_boards (company_name, website, board_url, last_checked_at)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(company_name) DO UPDATE SET
          website=excluded.website,
          board_url=excluded.board_url,
          last_checked_at=excluded.last_checked_at
        """,
        (company_name, website, board_url, last_checked_at),
    )
    conn.commit()
