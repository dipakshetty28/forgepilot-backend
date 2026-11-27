"""SQLite job metadata/events. LangGraph checkpoints live in a separate SQLite database."""
from __future__ import annotations
import json
import sqlite3
from threading import RLock
from datetime import datetime, timezone
from pathlib import Path


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Store:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.lock = RLock()
        with self.lock:
            self.conn.executescript("""
                CREATE TABLE IF NOT EXISTS jobs (
                    id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    status TEXT NOT NULL,
                    task TEXT NOT NULL,
                    state TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_id TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    type TEXT NOT NULL,
                    message TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS projects (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    repo TEXT NOT NULL COLLATE NOCASE UNIQUE,
                    base_branch TEXT NOT NULL,
                    description TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                );
            """)
            self.conn.commit()

    def bootstrap_project(self, *, name: str, repo: str, base_branch: str, description: str = "") -> dict:
        """Bootstrap a trusted initial project without needing a network call at startup."""
        import uuid
        with self.lock:
            found = self.conn.execute("SELECT * FROM projects WHERE repo=?", (repo,)).fetchone()
            if found:
                return dict(found)
            item = (uuid.uuid4().hex, name, repo, base_branch, description, now())
            self.conn.execute("INSERT INTO projects VALUES (?,?,?,?,?,?)", item)
            self.conn.commit()
        return self.get_project(item[0])

    def add_project(self, *, name: str, repo: str, base_branch: str, description: str = "") -> dict:
        import uuid
        item = (uuid.uuid4().hex, name, repo, base_branch, description, now())
        with self.lock:
            self.conn.execute("INSERT INTO projects VALUES (?,?,?,?,?,?)", item)
            self.conn.commit()
        return self.get_project(item[0])

    def get_project(self, project_id: str) -> dict | None:
        with self.lock:
            row = self.conn.execute("SELECT * FROM projects WHERE id=?", (project_id,)).fetchone()
        return dict(row) if row else None

    def project_for_repo(self, repo: str) -> dict | None:
        with self.lock:
            row = self.conn.execute("SELECT * FROM projects WHERE repo=?", (repo,)).fetchone()
        return dict(row) if row else None

    def list_projects(self) -> list[dict]:
        with self.lock:
            rows = self.conn.execute("SELECT * FROM projects ORDER BY created_at ASC, name ASC").fetchall()
        return [dict(row) for row in rows]

    def delete_project(self, project_id: str) -> bool:
        with self.lock:
            result = self.conn.execute("DELETE FROM projects WHERE id=?", (project_id,))
            self.conn.commit()
            return result.rowcount > 0

    def create(self, job_id: str, task: dict):
        timestamp = now()
        with self.lock:
            self.conn.execute("INSERT INTO jobs VALUES (?,?,?,?,?,?)",
                              (job_id, timestamp, timestamp, "running", json.dumps(task), "{}"))
            self.conn.commit()
        self.event(job_id, "created", "Task created; initial source files gathered")

    def update(self, job_id: str, status: str, state: dict):
        with self.lock:
            self.conn.execute("UPDATE jobs SET updated_at=?,status=?,state=? WHERE id=?",
                              (now(), status, json.dumps(state), job_id))
            self.conn.commit()

    def event(self, job_id: str, event_type: str, message: str):
        with self.lock:
            self.conn.execute("INSERT INTO events(job_id,timestamp,type,message) VALUES (?,?,?,?)",
                              (job_id, now(), event_type, message[:1200]))
            self.conn.commit()

    def get(self, job_id: str) -> dict | None:
        with self.lock:
            row = self.conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
            if not row:
                return None
            events = self.conn.execute("SELECT timestamp,type,message FROM events WHERE job_id=? ORDER BY id",
                                       (job_id,)).fetchall()
        result = dict(row)
        result["task"] = json.loads(result["task"])
        result["state"] = json.loads(result["state"])
        result["events"] = [dict(e) for e in events]
        return result

    def list(self, limit: int = 35) -> list[dict]:
        with self.lock:
            rows = self.conn.execute("SELECT id,status,created_at,updated_at,task FROM jobs ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
        return [dict(id=r["id"], status=r["status"], created_at=r["created_at"], updated_at=r["updated_at"], task=json.loads(r["task"])) for r in rows]

    def count(self) -> int:
        with self.lock:
            return int(self.conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0])
