"""Tests voor het StudentProfile: niveau, beheersing, fouten en herhaling."""

import pytest

from model.learner import Attempt, StudentProfile
from model.methods import Method, MethodFamily
from model.questions import Evaluation, Mistake, MistakeKind, Response, Verdict


def attempt(score, methods=("carnot",), mistake=None, difficulty=2, step=0, steps=1):
    verdict = Verdict.from_score(score)
    return Attempt("test", "Lien", "q", step, Response("x"), Evaluation(score, verdict, "", mistake),
                   frozenset(methods), difficulty=difficulty, step_count=steps)


def test_three_good_in_a_row_raise_level():
    profile = StudentProfile("Lien")
    for _ in range(3):
        profile.on_attempt(attempt(1.0))
    assert profile.level == 2 and profile.good_streak == 0


def test_two_bad_in_a_row_lower_level_but_not_below_one():
    profile = StudentProfile("Lien", start_level=2)
    profile.on_attempt(attempt(0.0))
    profile.on_attempt(attempt(0.0))
    assert profile.level == 1
    profile.on_attempt(attempt(0.0))
    profile.on_attempt(attempt(0.0))
    assert profile.level == 1


def test_partial_neither_raises_nor_lowers():
    profile = StudentProfile("Lien", start_level=3)
    profile.on_attempt(attempt(0.0))
    profile.on_attempt(attempt(0.6))  # breekt de reeks fouten
    profile.on_attempt(attempt(0.0))
    assert profile.level == 3


def test_level_never_above_max():
    profile = StudentProfile("Lien", start_level=5)
    for _ in range(6):
        profile.on_attempt(attempt(1.0))
    assert profile.level == 5


def test_mastery_moves_towards_scores_and_family_averages():
    profile = StudentProfile("Lien")
    profile.on_attempt(attempt(1.0, methods=("carnot",)))
    profile.on_attempt(attempt(0.0, methods=("simpson",)))
    assert profile.mastery_of("carnot") == pytest.approx(0.65)  # 0.7*0.5 + 0.3*1
    assert profile.mastery_of("simpson") == pytest.approx(0.35)
    assert profile.mastery_of("t-formules") is None

    gonio = MethodFamily("gonio", "Goniometrisch")
    for method_id in ("carnot", "simpson", "t-formules"):
        gonio.add(Method(method_id, method_id))
    assert profile.mastery(gonio) == pytest.approx(0.5)  # enkel geoefende tellen
    assert profile.weakest_methods() == ["simpson"]


def test_same_mistake_twice_puts_method_in_review():
    profile = StudentProfile("Lien")
    mistake = Mistake(MistakeKind.WRONG_METHOD, expected_method="carnot", given_method="simpson")
    profile.on_attempt(attempt(0.0, mistake=mistake))
    assert profile.review_queue() == ()
    profile.on_attempt(attempt(0.0, mistake=mistake))
    assert profile.review_queue() == ("carnot",)
    assert profile.pop_review() == "carnot" and profile.pop_review() is None


def test_slower_method_goes_to_review_immediately():
    profile = StudentProfile("Lien")
    slower = Mistake(MistakeKind.SLOWER_METHOD, expected_method="carnot", given_method="dubbele-partiele-integratie")
    profile.on_attempt(attempt(0.5, mistake=slower))
    assert profile.review_queue() == ("carnot",)


def test_wrong_expression_reviews_the_question_methods():
    profile = StudentProfile("Lien")
    wrong = Mistake(MistakeKind.WRONG_EXPRESSION)
    profile.on_attempt(attempt(0.0, methods=("substitutie",), mistake=wrong))
    profile.on_attempt(attempt(0.0, methods=("substitutie",), mistake=wrong))
    assert profile.review_queue() == ("substitutie",)


def test_start_level_is_checked():
    with pytest.raises(ValueError):
        StudentProfile("Lien", start_level=0)


# ---------- stap 6b: niveau per afgeronde oefening ----------
def test_level_counts_whole_questions_not_steps():
    profile = StudentProfile("Lien")
    for _ in range(3):                                  # drie oefeningen van twee stappen
        profile.on_attempt(attempt(1.0, step=0, steps=2))
        assert profile.level == 1                       # halverwege: nog niets beslist
        profile.on_attempt(attempt(1.0, step=1, steps=2))
    assert profile.level == 2 and profile.completed == 3


def test_question_score_is_the_average_of_its_steps():
    profile = StudentProfile("Lien", start_level=3)
    for _ in range(2):                                  # methode juist, primitieve fout: 0,5
        profile.on_attempt(attempt(1.0, step=0, steps=2, difficulty=3))
        profile.on_attempt(attempt(0.0, step=1, steps=2, difficulty=3))
    assert profile.level == 3                           # gedeeltelijk: niet omlaag


def test_refresher_does_not_promote_but_failing_it_can_demote():
    profile = StudentProfile("Lien", start_level=3)
    for _ in range(5):
        profile.on_attempt(attempt(1.0, difficulty=2))  # opfrissers goed
    assert profile.level == 3
    profile.on_attempt(attempt(0.0, difficulty=2))
    profile.on_attempt(attempt(0.0, difficulty=2))
    assert profile.level == 2                           # je kunt altijd terugzakken
