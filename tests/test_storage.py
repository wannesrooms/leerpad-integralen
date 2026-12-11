"""Contracttests: elke opslag (SQLite, Postgres) moet zich precies hetzelfde gedragen (LSP).

SQLite wordt altijd getest. Postgres enkel als je een TEST-databank opgeeft, bv. in PowerShell:
    $env:LEERPAD_TEST_DATABASE_URL = "postgresql://..."; pytest tests/test_storage.py
Gebruik daarvoor NOOIT je echte databank: de tests wissen de tabellen.
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta

import pytest

from model.learner import Attempt
from model.questions import Evaluation, Mistake, MistakeKind, Response, Verdict
from model.quiz import Quiz
from storage import SqliteStorageFactory, choose_factory

TEST_URL = os.environ.get("LEERPAD_TEST_DATABASE_URL")


@pytest.fixture(params=["sqlite", "postgres"])
def factory(request, tmp_path):
    if request.param == "sqlite":
        yield SqliteStorageFactory(tmp_path)
        return
    if not TEST_URL:
        pytest.skip("geen LEERPAD_TEST_DATABASE_URL ingesteld")
    pytest.importorskip("psycopg")
    from storage import PostgresStorageFactory
    result = PostgresStorageFactory(TEST_URL)
    with result._database.connection() as db:  # leeg beginnen
        db.execute("TRUNCATE attempts, students, quizzes, own_questions")
    yield result
    result._database.close()


def attempt(student="Lien", code="6WEA", at=None, value="t = x^2", mistake=True):
    return Attempt(
        quiz_code=code, student=student, question_id="q1", step_index=0,
        response=Response(value, 1),
        evaluation=Evaluation(0.4, Verdict.PARTIAL, "Bijna",
                              Mistake(MistakeKind.WRONG_METHOD, "a", "b") if mistake else None),
        methods=frozenset({"subst", "pi"}), difficulty=3,
        timestamp=at or datetime(2026, 12, 10, 9, 30), step_count=2,
    )


def test_attempts_round_trip(factory):
    repo = factory.attempts()
    first, second = attempt(), attempt(at=datetime(2026, 12, 10, 9, 31), value=2, mistake=False)
    repo.save(second)
    repo.save(first)
    repo.save(attempt(code="ANDERE"))
    assert repo.attempts("6WEA") == [first, second]  # oudste eerst, alles bewaard
    assert repo.attempts("6WEA")[1].response.value == 2  # een getal blijft een getal


def test_students_and_class_codes(factory):
    repo = factory.attempts()
    start = datetime(2026, 12, 10, 9, 0)
    repo.register_student("6WEA", "Lien", start)
    repo.register_student("6WEB", "Bram", start + timedelta(minutes=5))
    repo.register_student("6WEA", "Lien", start + timedelta(minutes=10))  # opnieuw gestart
    assert repo.students("6WEA") == {"Lien": start + timedelta(minutes=10)}
    assert repo.class_codes() == ["6WEA", "6WEB"]
    repo.save(attempt())
    repo.clear("6WEA")
    assert repo.attempts("6WEA") == [] and repo.students("6WEA") == {}
    assert repo.class_codes() == ["6WEB"]


def test_quizzes(factory):
    repo = factory.quizzes()
    quiz = Quiz("6WEA", title="Toets", length=None, seen_methods=("subst",),
                focus_methods=("pi",), excluded=("q7",))
    repo.save(quiz)
    repo.save(Quiz("6WEB"))
    assert repo.by_code("6WEA") == quiz
    repo.save(quiz.with_changes(is_open=False))
    assert repo.by_code("6WEA").is_open is False
    assert {q.code for q in repo.all()} == {"6WEA", "6WEB"}
    repo.delete("6WEA")
    assert repo.by_code("6WEA") is None


def test_own_questions(factory):
    store = factory.own_questions()
    before = store.version()
    store.add({"id": "eigen-001", "integral": r"\int x\,dx", "steps": []})
    store.add({"id": "eigen-002", "integral": r"\int 2x\,dx", "steps": []})
    after_add = store.version()
    assert after_add != before
    assert [r["id"] for r in store.records()] == ["eigen-001", "eigen-002"]
    assert store.records()[0]["integral"] == r"\int x\,dx"
    with pytest.raises(ValueError):
        store.add({"id": "eigen-001", "integral": "", "steps": []})
    store.delete("eigen-001")
    assert store.ids() == {"eigen-002"}
    assert store.version() != after_add


def test_choose_factory(tmp_path):
    assert not choose_factory(None, tmp_path).is_online
    assert not choose_factory("  ", tmp_path).is_online
