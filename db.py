"""
PostgreSQL storage layer. Two tables:
  - issues: raw crawled issue data + computed difficulty
  - embeddings: vector for each issue, stored as JSON text (fine at this scale)
  - discovered_repos: log of repos found via dynamic trending search each run
"""

import psycopg2
import psycopg2.extras
import json
from contextlib import contextmanager
from dotenv import load_dotenv

load_dotenv()

from config import (
    POSTGRES_HOST, POSTGRES_PORT, POSTGRES_DB,
    POSTGRES_USER, POSTGRES_PASSWORD
)


@contextmanager
def get_conn():
    conn = psycopg2.connect(
        host=POSTGRES_HOST,
        port=POSTGRES_PORT,
        dbname=POSTGRES_DB,
        user=POSTGRES_USER,
        password=POSTGRES_PASSWORD,
        cursor_factory=psycopg2.extras.RealDictCursor,
    )
    try:
        yield conn
    finally:
        conn.close()


def init_db():
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS issues (
                id SERIAL PRIMARY KEY,
                repo TEXT NOT NULL,
                language TEXT,
                issue_number INTEGER NOT NULL,
                title TEXT,
                body TEXT,
                labels TEXT,
                stars INTEGER,
                comment_count INTEGER,
                difficulty TEXT,
                url TEXT,
                has_open_pr INTEGER DEFAULT 0,
                crawled_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(repo, issue_number)
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS embeddings (
                issue_id INTEGER PRIMARY KEY REFERENCES issues(id),
                vector TEXT NOT NULL
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS discovered_repos (
                repo TEXT PRIMARY KEY,
                stars INTEGER,
                language TEXT,
                pushed_at TEXT,
                discovered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.commit()


def save_discovered_repo(repo_name: str, stars: int, language: str, pushed_at: str):
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO discovered_repos (repo, stars, language, pushed_at)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (repo) DO UPDATE SET
                stars = EXCLUDED.stars,
                language = EXCLUDED.language,
                pushed_at = EXCLUDED.pushed_at,
                discovered_at = CURRENT_TIMESTAMP
        """, (repo_name, stars, language, pushed_at))
        conn.commit()


def upsert_issue(issue: dict) -> int:
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO issues (repo, language, issue_number, title, body, labels, stars,
                                 comment_count, difficulty, url, has_open_pr)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (repo, issue_number) DO UPDATE SET
                language = EXCLUDED.language,
                title = EXCLUDED.title,
                body = EXCLUDED.body,
                labels = EXCLUDED.labels,
                stars = EXCLUDED.stars,
                comment_count = EXCLUDED.comment_count,
                difficulty = EXCLUDED.difficulty,
                url = EXCLUDED.url,
                has_open_pr = EXCLUDED.has_open_pr
            RETURNING id
        """, (
            issue["repo"], issue.get("language"), issue["issue_number"], issue["title"], issue["body"],
            json.dumps(issue["labels"]), issue["stars"], issue["comment_count"],
            issue["difficulty"], issue["url"], int(issue.get("has_open_pr", False)),
        ))
        row = cur.fetchone()
        conn.commit()
        return row["id"]


def save_embedding(issue_id: int, vector: list):
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO embeddings (issue_id, vector) VALUES (%s, %s)
            ON CONFLICT (issue_id) DO UPDATE SET vector = EXCLUDED.vector
        """, (issue_id, json.dumps(vector)))
        conn.commit()


def get_all_issues_with_embeddings():
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("""
            SELECT i.*, e.vector
            FROM issues i
            JOIN embeddings e ON i.id = e.issue_id
            WHERE i.has_open_pr = 0
        """)
        rows = cur.fetchall()
    results = []
    for row in rows:
        d = dict(row)
        d["labels"] = json.loads(d["labels"]) if d["labels"] else []
        d["vector"] = json.loads(d["vector"])
        results.append(d)
    return results


def get_issues_missing_embeddings():
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("""
            SELECT i.* FROM issues i
            LEFT JOIN embeddings e ON i.id = e.issue_id
            WHERE e.issue_id IS NULL
        """)
        rows = cur.fetchall()
    results = []
    for row in rows:
        d = dict(row)
        d["labels"] = json.loads(d["labels"]) if d["labels"] else []
        results.append(d)
    return results


def issue_count() -> int:
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) AS c FROM issues")
        return cur.fetchone()["c"]