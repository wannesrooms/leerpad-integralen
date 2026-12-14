"""Eigen vragen van de leraar: van formulier tot vraag in de quiz."""

import pytest

from model.accounts import Teacher
from model.learner import StudentProfile
from model.quiz import Quiz
from service import QuizService
from service.own_questions import OwnQuestionDraft, next_own_id
from storage import JsonQuestionStore


@pytest.fixture
def own_service(toolbox, bank, tmp_path):
    return QuizService(toolbox, bank, own_store=JsonQuestionStore(tmp_path / "eigen_vragen.json"))


DRAFT = OwnQuestionDraft(integrand=r"3x^2\cos(x^3)", difficulty=2,
                         scores=(("substitutie-afgeleide", 1.0),), method_hint="Leid $x^3$ af.",
                         primitive=r"\sin(x^3)")
KARIN = Teacher("karin", "Karin")


def test_record_has_the_same_format_as_the_bank():
    record = DRAFT.to_record("eigen-001")
    assert record["integral"] == r"\int 3x^2\cos(x^3)\,dx"
    assert [s["kind"] for s in record["steps"]] == ["method", "expression"]
    assert "status" not in record and "owner" not in record  # dat beslist de QuizService


def test_without_primitive_only_the_method_is_asked():
    record = OwnQuestionDraft("x", 1, (("grondformule", 1.0),)).to_record("eigen-002")
    assert [s["kind"] for s in record["steps"]] == ["method"]
    assert record["skill"] == "method_choice"


def test_next_own_id():
    assert next_own_id(set()) == "eigen-001"
    assert next_own_id({"eigen-001", "eigen-002"}) == "eigen-003"


def test_add_own_question_is_saved_and_used(own_service, tmp_path):
    question = own_service.add_own_question(DRAFT, KARIN)
    assert not question.approved and question.author == "Karin"  # eerst te controleren
    assert own_service.question(question.id) is not None
    assert (tmp_path / "eigen_vragen.json").exists()

    # een tweede service (zoals app.py naast leraar.py) ziet de vraag ook
    other = QuizService(own_service.catalog(), [], own_store=JsonQuestionStore(tmp_path / "eigen_vragen.json"))
    assert [q.id for q in other.own_questions()] == [question.id]
    assert other.own_questions()[0].owner == "karin"

    quiz = own_service.save_quiz(Quiz("EIGEN", focus_methods=("substitutie-afgeleide",), max_level=2))
    assert question.id in {q.id for q in own_service.quiz_pool(quiz)}

    own_service.archive_own_question(question.id, KARIN)
    assert own_service.question(question.id) is None


def test_wrong_primitive_is_refused(own_service):
    wrong = OwnQuestionDraft(r"3x^2\cos(x^3)", 2, (("substitutie-afgeleide", 1.0),), primitive=r"\cos(x^3)")
    with pytest.raises(ValueError, match="klopt niet"):
        own_service.add_own_question(wrong, KARIN)
    assert own_service.own_questions() == ()


def test_unreadable_latex_is_refused(own_service):
    with pytest.raises(ValueError):
        own_service.add_own_question(OwnQuestionDraft(r"\frac{1}{", 2, (("grondformule", 1.0),)), KARIN)


# ---------- stap 6b: bewaren en terugzetten ----------
def test_export_and_import_into_an_empty_store(own_service, toolbox, bank, tmp_path):
    own_service.add_own_question(DRAFT, KARIN)
    text = own_service.export_own_questions(KARIN)

    fresh = QuizService(toolbox, bank, own_store=JsonQuestionStore(tmp_path / "andere_pc.json"))
    report = fresh.import_own_questions(text, KARIN)
    assert len(report.added) == 1 and not report.errors
    assert fresh.own_questions()[0].question.integral.latex() == DRAFT.integral_latex()

    again = fresh.import_own_questions(text, KARIN)              # twee keer plakken kan geen kwaad
    assert again.added == [] and len(again.skipped) == 1


def test_import_reports_bad_questions_and_keeps_the_good(own_service):
    good = DRAFT.to_record("eigen-001")
    bad = OwnQuestionDraft(r"3x^2\cos(x^3)", 2, (("substitutie-afgeleide", 1.0),),
                           primitive=r"\cos(x^3)").to_record("eigen-002")
    bad["integral"] = r"\int 3x^2\cos(x^3) + 0\,dx"     # andere integraal, foute primitieve
    import json
    report = own_service.import_own_questions(json.dumps({"questions": [good, bad]}), KARIN)
    assert report.added == ["eigen-001"] and len(report.errors) == 1


def test_import_refuses_garbage(own_service):
    with pytest.raises(ValueError):
        own_service.import_own_questions("dit is geen export", KARIN)


def test_copy_quiz_to_another_class(own_service):
    from model.quiz import Quiz
    own_service.save_quiz(Quiz("6WEA", "Toets", length=7, focus_methods=("carnot",)))
    copy = own_service.copy_quiz("6wea", "6web")
    assert copy.code == "6WEB" and copy.length == 7 and copy.focus_methods == ("carnot",)
