"""Een resultatenbestand van vóór stap 6b (zonder kolom step_count) blijft bruikbaar."""

import sqlite3
from contextlib import closing

from storage import SqliteAttemptRepository
from storage.sqlite_repository import _SCHEMA


def test_old_results_file_gets_the_new_column(tmp_path):
    path = tmp_path / "oud.sqlite"
    old_schema = _SCHEMA.replace(",\n    step_count      INTEGER NOT NULL DEFAULT 1", "")
    assert "step_count" not in old_schema
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript(old_schema)
        db.execute("INSERT INTO attempts (class_code, student, question_id, step_index, response, "
                   "response_is_int, hints_used, score, verdict, feedback, methods, difficulty, "
                   "created) VALUES ('6WEA', 'Lien', 'q', 0, 'x', 0, 0, 1.0, 'CORRECT', '', "
                   "'carnot', 2, '2026-12-09T10:00:00')")
    repo = SqliteAttemptRepository(path)
    [attempt] = repo.attempts("6WEA")
    assert attempt.step_count == 1 and attempt.completes_question
