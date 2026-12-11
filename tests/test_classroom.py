"""Tests voor de opslag (SQLite) en het klasoverzicht van de leraar."""

from datetime import datetime, timedelta

import pytest

from model.classroom import ClassOverview, Status
from model.learner import Attempt, InMemoryAttemptRepository, ResultRecorder
from model.questions import Evaluation, Mistake, MistakeKind, Response, Verdict
from storage import SqliteAttemptRepository

NOW = datetime(2026, 12, 9, 10, 0)


def attempt(student="Lien", score=1.0, minutes_ago=1, code="6WEA", value="x", mistake=None):
    verdict = Verdict.from_score(score)
    return Attempt(code, student, "q1", 0, Response(value, 1), Evaluation(score, verdict, "ok", mistake),
                   frozenset({"substitutie-afgeleide"}), 2, NOW - timedelta(minutes=minutes_ago))


@pytest.fixture(params=["geheugen", "sqlite"])
def repository(request, tmp_path):
    if request.param == "sqlite":
        return SqliteAttemptRepository(tmp_path / "test.sqlite")
    return InMemoryAttemptRepository()


def test_repository_round_trip(repository):
    original = attempt(value=2, mistake=Mistake(MistakeKind.WRONG_METHOD, "a", "b"), score=0.0)
    repository.save(original)
    repository.save(attempt(code="ANDERE"))
    assert repository.attempts("6WEA") == [original]  # alles komt identiek terug


def test_students_and_class_codes(repository):
    repository.register_student("OUD", "Lien", NOW - timedelta(days=1))
    repository.register_student("6WEA", "Lien", NOW)
    repository.register_student("6WEA", "Jonas", NOW)
    assert repository.class_codes() == ["6WEA", "OUD"]
    assert set(repository.students("6WEA")) == {"Lien", "Jonas"}
    repository.clear("6WEA")
    assert repository.students("6WEA") == {} and repository.class_codes() == ["OUD"]


def test_recorder_saves_every_attempt(repository):
    ResultRecorder(repository).on_attempt(attempt())
    assert len(repository.attempts("6WEA")) == 1


def test_overview_status_level_and_help(toolbox):
    attempts = [attempt("Lien", 1.0, m) for m in (9, 8, 7)]         # 3 juist: niveau 2
    attempts += [attempt("Jonas", 0.0, m) for m in (30, 29, 28)]    # 3 fout, lang geleden
    rows = ClassOverview(toolbox).build(attempts, {"Mira": NOW}, now=NOW)
    by_name = {r.student: r for r in rows}
    assert rows[0].student == "Jonas"                               # hulp nodig staat bovenaan
    assert by_name["Jonas"].needs_help and by_name["Jonas"].status is Status.AWAY
    assert by_name["Lien"].level == 2 and by_name["Lien"].status is Status.IDLE
    assert by_name["Mira"].steps_answered == 0 and by_name["Mira"].status is Status.ACTIVE
    assert by_name["Lien"].recent_score == 1.0
    family = toolbox.family_of("substitutie-afgeleide").name
    assert by_name["Lien"].family_mastery[family] > 0.5
