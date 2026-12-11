"""AttemptRepository met SQLite: één bestand, geen server nodig, zit in Python zelf.

Alle leerlingen die met dezelfde Streamlit-server verbonden zijn, schrijven in
hetzelfde bestand; het lerarenscherm (leraar.py) leest het. Elke methode opent een
eigen korte verbinding, want Streamlit bedient elke browser in een andere thread.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

from model.learner import Attempt, AttemptRepository
from model.questions import Evaluation, Mistake, MistakeKind, Response, Verdict

_SCHEMA = """
CREATE TABLE IF NOT EXISTS attempts (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    class_code      TEXT NOT NULL,
    student         TEXT NOT NULL,
    question_id     TEXT NOT NULL,
    step_index      INTEGER NOT NULL,
    response        TEXT NOT NULL,
    response_is_int INTEGER NOT NULL,
    hints_used      INTEGER NOT NULL,
    score           REAL NOT NULL,
    verdict         TEXT NOT NULL,
    feedback        TEXT NOT NULL,
    mistake_kind    TEXT,
    expected_method TEXT,
    given_method    TEXT,
    methods         TEXT NOT NULL,
    difficulty      INTEGER NOT NULL,
    created         TEXT NOT NULL,
    step_count      INTEGER NOT NULL DEFAULT 1
);
CREATE INDEX IF NOT EXISTS attempts_class ON attempts (class_code, created);
CREATE TABLE IF NOT EXISTS students (
    class_code TEXT NOT NULL,
    student    TEXT NOT NULL,
    started    TEXT NOT NULL,
    PRIMARY KEY (class_code, student)
);
"""


class SqliteAttemptRepository(AttemptRepository):
    def __init__(self, path: str | Path) -> None:
        self._path = str(path)
        with closing(self._connect()) as db, db:
            db.executescript(_SCHEMA)
            # oudere bestanden (van vóór stap 6b) hebben de kolom step_count nog niet
            columns = {row[1] for row in db.execute("PRAGMA table_info(attempts)")}
            if "step_count" not in columns:
                db.execute("ALTER TABLE attempts ADD COLUMN step_count INTEGER NOT NULL DEFAULT 1")

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self._path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")  # lezen en schrijven tegelijk mag
        return db

    # ---------- schrijven ----------
    def save(self, attempt: Attempt) -> None:
        mistake = attempt.evaluation.mistake
        row = (
            attempt.quiz_code, attempt.student, attempt.question_id, attempt.step_index,
            str(attempt.response.value), isinstance(attempt.response.value, int),
            attempt.response.hints_used, attempt.evaluation.score,
            attempt.evaluation.verdict.name, attempt.evaluation.feedback,
            mistake.kind.name if mistake else None,
            mistake.expected_method if mistake else None,
            mistake.given_method if mistake else None,
            ",".join(sorted(attempt.methods)), attempt.difficulty,
            attempt.timestamp.isoformat(), attempt.step_count,
        )
        with closing(self._connect()) as db, db:  # 'with db' = commit of rollback
            db.execute(f"INSERT INTO attempts (class_code, student, question_id, step_index, "
                       f"response, response_is_int, hints_used, score, verdict, feedback, "
                       f"mistake_kind, expected_method, given_method, methods, difficulty, "
                       f"created, step_count) VALUES ({', '.join('?' * len(row))})", row)

    def register_student(self, class_code: str, student: str, at: datetime) -> None:
        with closing(self._connect()) as db, db:
            db.execute("INSERT INTO students VALUES (?, ?, ?) "
                       "ON CONFLICT (class_code, student) DO UPDATE SET started = excluded.started",
                       (class_code, student, at.isoformat()))

    def clear(self, class_code: str) -> None:
        with closing(self._connect()) as db, db:
            db.execute("DELETE FROM attempts WHERE class_code = ?", (class_code,))
            db.execute("DELETE FROM students WHERE class_code = ?", (class_code,))

    # ---------- lezen ----------
    def attempts(self, class_code: str) -> list[Attempt]:
        with closing(self._connect()) as db:
            rows = db.execute("SELECT * FROM attempts WHERE class_code = ? ORDER BY created, id",
                              (class_code,)).fetchall()
        return [self._to_attempt(row) for row in rows]

    def students(self, class_code: str) -> dict[str, datetime]:
        with closing(self._connect()) as db:
            rows = db.execute("SELECT student, started FROM students WHERE class_code = ?",
                              (class_code,)).fetchall()
        return {student: datetime.fromisoformat(started) for student, started in rows}

    def class_codes(self) -> list[str]:
        with closing(self._connect()) as db:
            rows = db.execute("SELECT class_code FROM students GROUP BY class_code "
                              "ORDER BY MAX(started) DESC").fetchall()
        return [code for (code,) in rows]

    @staticmethod
    def _to_attempt(row: tuple) -> Attempt:
        (_, code, student, question_id, step_index, response, is_int, hints, score, verdict,
         feedback, mistake_kind, expected, given, methods, difficulty, created, step_count) = row
        mistake = Mistake(MistakeKind[mistake_kind], expected, given) if mistake_kind else None
        return Attempt(
            quiz_code=code,
            student=student,
            question_id=question_id,
            step_index=step_index,
            response=Response(int(response) if is_int else response, hints),
            evaluation=Evaluation(score, Verdict[verdict], feedback, mistake),
            methods=frozenset(m for m in methods.split(",") if m),
            difficulty=difficulty,
            step_count=step_count,
            timestamp=datetime.fromisoformat(created),
        )
