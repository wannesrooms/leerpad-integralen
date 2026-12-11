"""Tests voor stap 6: filters (Composite), Quiz, opslag en de quiz in de QuizService."""

import pytest

from model.learner import StudentProfile
from model.quiz import (
    AllOf,
    ApprovedFilter,
    DifficultyFilter,
    ExcludeFilter,
    FocusMethodsFilter,
    InMemoryQuizRepository,
    Quiz,
    SeenMethodsFilter,
)
from storage import SqliteQuizRepository


# ---------- filters ----------
def test_empty_all_of_accepts_everything(bank):
    assert AllOf().apply(bank) == list(bank)


def test_difficulty_filter(bank):
    assert {q.difficulty for q in DifficultyFilter(2, 3).apply(bank)} == {2, 3}
    with pytest.raises(ValueError):
        DifficultyFilter(4, 2)


def test_seen_methods_means_all_target_methods_seen(bank):
    seen = {"grondformule", "substitutie-afgeleide"}
    chosen = SeenMethodsFilter(seen).apply(bank)
    assert chosen and all(q.target_methods <= seen for q in chosen)


def test_focus_means_at_least_one_target_method(bank):
    chosen = FocusMethodsFilter({"carnot"}).apply(bank)
    assert chosen and all("carnot" in q.target_methods for q in chosen)


def test_composite_combines_parts(bank):
    combined = AllOf([DifficultyFilter(3, 3), FocusMethodsFilter({"carnot"})])
    assert combined.apply(bank) == [q for q in bank
                                    if q.difficulty == 3 and "carnot" in q.target_methods]


def test_exclude_and_approved(bank):
    first = bank[0].id
    assert first not in {q.id for q in ExcludeFilter({first}).apply(bank)}
    assert all(q.approved for q in ApprovedFilter().apply(bank))


# ---------- Quiz ----------
def test_quiz_filter_expands_families(toolbox, bank):
    family = toolbox.families()[0]
    quiz = Quiz("6WEA", seen_methods=(family.id,))
    chosen = quiz.build_filter(toolbox).apply(bank)
    allowed = toolbox.expand([family.id])
    assert chosen and all(q.target_methods <= allowed for q in chosen)


def test_quiz_round_trips_through_a_dict():
    quiz = Quiz("6WEA", "Toets", length=None, seen_methods=("grondformule",),
                 focus_methods=("carnot",), min_level=2, excluded=("a",))
    assert Quiz.from_dict(quiz.to_dict()) == quiz


def test_quiz_invariants():
    with pytest.raises(ValueError):
        Quiz("6WEA", min_level=4, max_level=2)
    with pytest.raises(ValueError):
        Quiz("")


@pytest.mark.parametrize("make", [lambda tmp: InMemoryQuizRepository(),
                                  lambda tmp: SqliteQuizRepository(tmp / "test.sqlite")])
def test_quiz_repositories(tmp_path, make):
    repo = make(tmp_path)
    repo.save(Quiz("6WEA", "eerste"))
    repo.save(Quiz("6WEA", "tweede"))       # zelfde code: vervangen
    assert repo.by_code("6WEA").title == "tweede"
    assert [q.code for q in repo.all()] == ["6WEA"]
    repo.delete("6WEA")
    assert repo.by_code("6WEA") is None


# ---------- QuizService ----------
def test_class_quiz_decides_pool_length_and_strategy(service):
    quiz = service.save_quiz(Quiz(" 6wea ", focus_methods=("carnot",), length=3, strategy="vast"))
    assert quiz.code == "6WEA"
    session = service.start_practice(StudentProfile("Lien"), "adaptief", length=20, class_code="6wea")
    assert session.length == 3
    allowed = {q.id for q in service.quiz_pool(quiz)}
    assert session.current_question().id in allowed


def test_closed_or_empty_quiz_cannot_start(service):
    service.save_quiz(Quiz("DICHT", is_open=False))
    with pytest.raises(ValueError, match="gesloten"):
        service.start_practice(StudentProfile("Lien"), class_code="dicht")
    service.save_quiz(Quiz("LEEG", seen_methods=(), min_level=1, max_level=1,
                           focus_methods=("carnot",)))
    with pytest.raises(ValueError, match="geen vragen"):
        service.start_practice(StudentProfile("Lien"), class_code="leeg")


def test_unknown_class_code_is_free_practice(service):
    session = service.start_practice(StudentProfile("Lien"), length=5, class_code="ZONDER-QUIZ")
    assert session.length == 5


def test_methods_only_quiz_has_no_primitive_steps(service):
    quiz = service.save_quiz(Quiz("M", methods_only=True))
    assert all(not s.asks_final_answer for q in service.quiz_pool(quiz) for s in q.steps())


def test_excluded_questions_can_be_shown_again(service, bank):
    quiz = service.save_quiz(Quiz("X", excluded=(bank[0].id,)))
    assert bank[0].id not in {q.id for q in service.quiz_pool(quiz)}
    assert bank[0].id in {q.id for q in service.quiz_pool(quiz, include_excluded=True)}
