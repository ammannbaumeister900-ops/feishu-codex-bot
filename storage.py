from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class TaskStore:
    def __init__(self, sqlite_path: str) -> None:
        self.sqlite_path = Path(sqlite_path)
        self.sqlite_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_db()

    @contextmanager
    def connect(self):
        conn = sqlite3.connect(self.sqlite_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def init_db(self) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    project TEXT NOT NULL,
                    task TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    chat_id TEXT,
                    message_id TEXT,
                    status TEXT NOT NULL,
                    started_at TEXT NOT NULL,
                    finished_at TEXT,
                    summary TEXT
                )
                """
            )

    def create_task(
        self,
        project: str,
        task: str,
        user_id: str,
        chat_id: str | None,
        message_id: str | None,
    ) -> int:
        now = datetime.now(timezone.utc).isoformat()
        with self.connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO tasks
                    (project, task, user_id, chat_id, message_id, status, started_at)
                VALUES (?, ?, ?, ?, ?, 'running', ?)
                """,
                (project, task, user_id, chat_id, message_id, now),
            )
            return int(cur.lastrowid)

    def finish_task(self, task_id: int, status: str, summary: str) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self.connect() as conn:
            conn.execute(
                """
                UPDATE tasks
                SET status = ?, finished_at = ?, summary = ?
                WHERE id = ?
                """,
                (status, now, summary[:8000], task_id),
            )

    def list_recent(self, limit: int = 10) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT id, project, task, user_id, status, started_at, finished_at, summary
                FROM tasks
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]
