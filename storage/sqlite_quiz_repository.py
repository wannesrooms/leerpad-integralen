"""QuizRepository met SQLite: in hetzelfde bestand als de pogingen (data/resultaten.sqlite).

Een quiz is een handvol instellingen; we bewaren ze als één JSON-tekst per klascode.
Zo hoeft de tabel niet te veranderen als er later een instelling bijkomt.
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

from model.quiz import Quiz, QuizRepository

_SCHEMA = """
CREATE TABLE IF NOT EXISTS quizzes (
    code     TEXT PRIMARY KEY,
    settings TEXT NOT NULL,
    updated  TEXT NOT NULL
);
"""


class SqliteQuizRepository(QuizRepository):
    def __init__(self, path: str | Path) -> None:
        self._path = str(path)
        with closing(self._connect()) as db, db:
            db.executescript(_SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self._path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        return db

    def save(self, quiz: Quiz) -> None:
        with closing(self._connect()) as db, db:
            db.execute("INSERT INTO quizzes VALUES (?, ?, ?) ON CONFLICT (code) DO UPDATE "
                       "SET settings = excluded.settings, updated = excluded.updated",
                       (quiz.code, json.dumps(quiz.to_dict(), ensure_ascii=False),
                        datetime.now().isoformat()))

    def by_code(self, code: str) -> Quiz | None:
        with closing(self._connect()) as db:
            row = db.execute("SELECT settings FROM quizzes WHERE code = ?", (code,)).fetchone()
        return Quiz.from_dict(json.loads(row[0])) if row else None

    def all(self) -> list[Quiz]:
        with closing(self._connect()) as db:
            rows = db.execute("SELECT settings FROM quizzes ORDER BY updated DESC").fetchall()
        return [Quiz.from_dict(json.loads(settings)) for (settings,) in rows]

    def delete(self, code: str) -> None:
        with closing(self._connect()) as db, db:
            db.execute("DELETE FROM quizzes WHERE code = ?", (code,))
