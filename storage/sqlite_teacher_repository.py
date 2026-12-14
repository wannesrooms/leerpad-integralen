"""TeacherRepository met SQLite: in hetzelfde bestand als pogingen en quizzen (data/resultaten.sqlite)."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

from model.accounts import TeacherRecord, TeacherRepository

_SCHEMA = """
CREATE TABLE IF NOT EXISTS teachers (
    username TEXT PRIMARY KEY,
    name     TEXT NOT NULL,
    pin_hash TEXT NOT NULL,
    salt     TEXT NOT NULL,
    created  TEXT NOT NULL
);
"""
_COLUMNS = "username, name, pin_hash, salt, created"


class SqliteTeacherRepository(TeacherRepository):
    def __init__(self, path: str | Path) -> None:
        self._path = str(path)
        with closing(self._connect()) as db, db:
            db.executescript(_SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self._path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        return db

    def add(self, record: TeacherRecord) -> None:
        try:
            with closing(self._connect()) as db, db:
                db.execute(f"INSERT INTO teachers ({_COLUMNS}) VALUES (?, ?, ?, ?, ?)",
                           (record.username, record.name, record.pin_hash, record.salt,
                            record.created.isoformat()))
        except sqlite3.IntegrityError as error:
            raise ValueError(f"'{record.name}' bestaat al.") from error

    def get(self, username: str) -> TeacherRecord | None:
        with closing(self._connect()) as db:
            row = db.execute(f"SELECT {_COLUMNS} FROM teachers WHERE username = ?", (username,)).fetchone()
        return _to_record(row) if row else None

    def all(self) -> list[TeacherRecord]:
        with closing(self._connect()) as db:
            rows = db.execute(f"SELECT {_COLUMNS} FROM teachers ORDER BY username").fetchall()
        return [_to_record(row) for row in rows]

    def update(self, record: TeacherRecord) -> None:
        with closing(self._connect()) as db, db:
            changed = db.execute("UPDATE teachers SET name = ?, pin_hash = ?, salt = ? WHERE username = ?",
                                 (record.name, record.pin_hash, record.salt, record.username)).rowcount
        if not changed:
            raise KeyError(record.username)


def _to_record(row: tuple) -> TeacherRecord:
    username, name, pin_hash, salt, created = row
    return TeacherRecord(username, name, pin_hash, salt, datetime.fromisoformat(created))
