"""Opslag in een online Postgres-databank (bv. gratis bij Neon), voor de app op Streamlit Cloud.

Waarom? Op Streamlit Community Cloud is de schijf tijdelijk: bij elke herstart of push
is data/resultaten.sqlite weer leeg. Een databank op een andere server blijft bestaan.

Dezelfde interfaces als de SQLite-versie (Repository-patroon), dus de rest van de
app merkt het verschil niet:
- PostgresAttemptRepository  (AttemptRepository: pogingen en gestarte leerlingen)
- PostgresQuizRepository     (QuizRepository: de quizzen van de leraren)
- PostgresQuestionStore      (OwnQuestionRepository: eigen vragen van leraren)
- PostgresTeacherRepository  (TeacherRepository: geregistreerde leraren, enkel een hash van de pincode)

PostgresDatabase houdt een kleine pool van open verbindingen bij: een nieuwe verbinding
over het internet kost een paar honderd milliseconden, een verbinding uit de pool niets.
Alle repositories delen dezelfde pool (aggregatie: de databank bestaat los van hen).
"""

from __future__ import annotations

import json
import threading
import time
from datetime import datetime
from typing import Any

from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from model.accounts import TeacherRecord, TeacherRepository
from model.learner import Attempt, AttemptRepository
from model.questions import Evaluation, Mistake, MistakeKind, OwnQuestionRepository, Response, Verdict
from model.quiz import Quiz, QuizRepository

_SCHEMA = """
CREATE TABLE IF NOT EXISTS attempts (
    id              BIGSERIAL PRIMARY KEY,
    class_code      TEXT NOT NULL,
    student         TEXT NOT NULL,
    question_id     TEXT NOT NULL,
    step_index      INTEGER NOT NULL,
    response        TEXT NOT NULL,
    response_is_int BOOLEAN NOT NULL,
    hints_used      INTEGER NOT NULL,
    score           DOUBLE PRECISION NOT NULL,
    verdict         TEXT NOT NULL,
    feedback        TEXT NOT NULL,
    mistake_kind    TEXT,
    expected_method TEXT,
    given_method    TEXT,
    methods         TEXT NOT NULL,
    difficulty      INTEGER NOT NULL,
    created         TIMESTAMP NOT NULL,
    step_count      INTEGER NOT NULL DEFAULT 1
);
CREATE INDEX IF NOT EXISTS attempts_class ON attempts (class_code, created);
CREATE TABLE IF NOT EXISTS students (
    class_code TEXT NOT NULL,
    student    TEXT NOT NULL,
    started    TIMESTAMP NOT NULL,
    PRIMARY KEY (class_code, student)
);
CREATE TABLE IF NOT EXISTS quizzes (
    code     TEXT PRIMARY KEY,
    settings JSONB NOT NULL,
    updated  TIMESTAMP NOT NULL
);
CREATE TABLE IF NOT EXISTS own_questions (
    seq    BIGSERIAL,
    id     TEXT PRIMARY KEY,
    record JSONB NOT NULL,
    added  TIMESTAMP NOT NULL
);
-- migratie (leraaraccounts): bij elke wijziging krijgt 'changed' een nieuw volgnummer,
-- zodat version() ook een bewerkte vraag opmerkt. Bestaande databanken krijgen de kolom erbij.
ALTER TABLE own_questions ADD COLUMN IF NOT EXISTS changed BIGINT NOT NULL DEFAULT 0;
CREATE TABLE IF NOT EXISTS teachers (
    username TEXT PRIMARY KEY,
    name     TEXT NOT NULL,
    pin_hash TEXT NOT NULL,
    salt     TEXT NOT NULL,
    created  TIMESTAMP NOT NULL
);
"""


class PostgresDatabase:
    """Eén pool met verbindingen naar de databank; maakt de tabellen als ze er nog niet zijn."""

    def __init__(self, url: str, max_connections: int = 5) -> None:
        self._pool = ConnectionPool(
            url,
            min_size=1,
            max_size=max_connections,
            max_idle=60,  # Neon sluit na 5 min stilte; oude verbindingen niet bijhouden
            check=ConnectionPool.check_connection,  # test een verbinding vóór gebruik
            # prepare_threshold None: werkt ook achter een 'pooler' (Neon -pooler, Supabase)
            kwargs={"prepare_threshold": None},
            open=True,
        )
        with self.connection() as db:
            db.execute(_SCHEMA)

    def connection(self):
        """with database.connection() as db: ... = één transactie (commit, of rollback bij een fout)."""
        return self._pool.connection()

    def close(self) -> None:
        self._pool.close()


class PostgresAttemptRepository(AttemptRepository):
    _COLUMNS = ("class_code, student, question_id, step_index, response, response_is_int, "
                "hints_used, score, verdict, feedback, mistake_kind, expected_method, "
                "given_method, methods, difficulty, created, step_count")

    def __init__(self, database: PostgresDatabase) -> None:
        self._db = database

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
            attempt.timestamp, attempt.step_count,
        )
        with self._db.connection() as db:
            db.execute(f"INSERT INTO attempts ({self._COLUMNS}) "
                       f"VALUES ({', '.join(['%s'] * len(row))})", row)

    def register_student(self, class_code: str, student: str, at: datetime) -> None:
        with self._db.connection() as db:
            db.execute("INSERT INTO students VALUES (%s, %s, %s) ON CONFLICT (class_code, student) "
                       "DO UPDATE SET started = excluded.started", (class_code, student, at))

    def clear(self, class_code: str) -> None:
        with self._db.connection() as db:
            db.execute("DELETE FROM attempts WHERE class_code = %s", (class_code,))
            db.execute("DELETE FROM students WHERE class_code = %s", (class_code,))

    # ---------- lezen ----------
    def attempts(self, class_code: str) -> list[Attempt]:
        with self._db.connection() as db:
            rows = db.execute(f"SELECT {self._COLUMNS} FROM attempts WHERE class_code = %s "
                              "ORDER BY created, id", (class_code,)).fetchall()
        return [self._to_attempt(row) for row in rows]

    def students(self, class_code: str) -> dict[str, datetime]:
        with self._db.connection() as db:
            rows = db.execute("SELECT student, started FROM students WHERE class_code = %s",
                              (class_code,)).fetchall()
        return dict(rows)

    def class_codes(self) -> list[str]:
        with self._db.connection() as db:
            rows = db.execute("SELECT class_code FROM students GROUP BY class_code "
                              "ORDER BY MAX(started) DESC").fetchall()
        return [code for (code,) in rows]

    @staticmethod
    def _to_attempt(row: tuple) -> Attempt:
        (code, student, question_id, step_index, response, is_int, hints, score, verdict,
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
            timestamp=created,
        )


class PostgresQuizRepository(QuizRepository):
    """Zoals de SQLite-versie: de instellingen van een quiz als één JSON per klascode."""

    def __init__(self, database: PostgresDatabase) -> None:
        self._db = database

    def save(self, quiz: Quiz) -> None:
        with self._db.connection() as db:
            db.execute("INSERT INTO quizzes VALUES (%s, %s, %s) ON CONFLICT (code) DO UPDATE "
                       "SET settings = excluded.settings, updated = excluded.updated",
                       (quiz.code, Jsonb(quiz.to_dict()), datetime.now()))

    def by_code(self, code: str) -> Quiz | None:
        with self._db.connection() as db:
            row = db.execute("SELECT settings FROM quizzes WHERE code = %s", (code,)).fetchone()
        return Quiz.from_dict(_as_dict(row[0])) if row else None

    def all(self) -> list[Quiz]:
        with self._db.connection() as db:
            rows = db.execute("SELECT settings FROM quizzes ORDER BY updated DESC").fetchall()
        return [Quiz.from_dict(_as_dict(settings)) for (settings,) in rows]

    def delete(self, code: str) -> None:
        with self._db.connection() as db:
            db.execute("DELETE FROM quizzes WHERE code = %s", (code,))


class PostgresQuestionStore(OwnQuestionRepository):
    """Eigen vragen van leraren in de tabel own_questions (één JSON-record per vraag).

    version() wordt bij elke klik van elke leerling gevraagd. Om de databank niet telkens
    te storen, onthouden we het antwoord CACHE_SECONDS lang: een nieuwe eigen vraag
    verschijnt bij de leerlingen dus na hoogstens een paar seconden.
    """

    CACHE_SECONDS = 5.0

    def __init__(self, database: PostgresDatabase) -> None:
        self._db = database
        self._lock = threading.Lock()
        self._cached: tuple[float, int] | None = None  # (tijdstip, versie)

    def version(self) -> int:
        with self._lock:
            if self._cached and time.monotonic() - self._cached[0] < self.CACHE_SECONDS:
                return self._cached[1]
        with self._db.connection() as db:
            count, last = db.execute("SELECT COUNT(*), COALESCE(GREATEST(MAX(seq), MAX(changed)), 0) "
                                     "FROM own_questions").fetchone()
        # Bijvoegen verhoogt MAX(seq), bewerken MAX(changed) (zelfde teller), verwijderen
        # verlaagt COUNT: elke wijziging geeft een ander getal.
        version = int(last) * 1_000_000 + int(count)
        with self._lock:
            self._cached = (time.monotonic(), version)
        return version

    def records(self) -> list[dict[str, Any]]:
        with self._db.connection() as db:
            rows = db.execute("SELECT record FROM own_questions ORDER BY seq").fetchall()
        return [_as_dict(record) for (record,) in rows]

    def add(self, record: dict[str, Any]) -> None:
        with self._db.connection() as db:
            inserted = db.execute(
                "INSERT INTO own_questions (id, record, added) VALUES (%s, %s, %s) "
                "ON CONFLICT (id) DO NOTHING", (record["id"], Jsonb(record), datetime.now())).rowcount
        if not inserted:
            raise ValueError(f"De id '{record['id']}' bestaat al.")
        self._forget_version()

    def update(self, record: dict[str, Any]) -> None:
        with self._db.connection() as db:
            updated = db.execute(
                "UPDATE own_questions SET record = %s, "
                "changed = nextval(pg_get_serial_sequence('own_questions', 'seq')) WHERE id = %s",
                (Jsonb(record), record["id"])).rowcount
        if not updated:
            raise KeyError(record["id"])
        self._forget_version()

    def delete(self, question_id: str) -> None:
        with self._db.connection() as db:
            db.execute("DELETE FROM own_questions WHERE id = %s", (question_id,))
        self._forget_version()

    def _forget_version(self) -> None:
        with self._lock:
            self._cached = None


class PostgresTeacherRepository(TeacherRepository):
    _COLUMNS = "username, name, pin_hash, salt, created"

    def __init__(self, database: PostgresDatabase) -> None:
        self._db = database

    def add(self, record: TeacherRecord) -> None:
        with self._db.connection() as db:
            inserted = db.execute(
                f"INSERT INTO teachers ({self._COLUMNS}) VALUES (%s, %s, %s, %s, %s) "
                "ON CONFLICT (username) DO NOTHING",
                (record.username, record.name, record.pin_hash, record.salt, record.created)).rowcount
        if not inserted:
            raise ValueError(f"'{record.name}' bestaat al.")

    def get(self, username: str) -> TeacherRecord | None:
        with self._db.connection() as db:
            row = db.execute(f"SELECT {self._COLUMNS} FROM teachers WHERE username = %s",
                             (username,)).fetchone()
        return TeacherRecord(*row) if row else None

    def all(self) -> list[TeacherRecord]:
        with self._db.connection() as db:
            rows = db.execute(f"SELECT {self._COLUMNS} FROM teachers ORDER BY username").fetchall()
        return [TeacherRecord(*row) for row in rows]

    def update(self, record: TeacherRecord) -> None:
        with self._db.connection() as db:
            changed = db.execute("UPDATE teachers SET name = %s, pin_hash = %s, salt = %s "
                                 "WHERE username = %s",
                                 (record.name, record.pin_hash, record.salt, record.username)).rowcount
        if not changed:
            raise KeyError(record.username)


def _as_dict(value: Any) -> dict[str, Any]:
    """JSONB komt normaal al als dict terug; tekst (bv. na een handmatige import) ook aanvaarden."""
    return json.loads(value) if isinstance(value, str) else value
