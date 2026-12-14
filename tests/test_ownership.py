"""Stap 8: leraaraccounts, eigenaar en status van eigen vragen, archief en migratie."""

import json

import pytest

from model.accounts import Access, AccessGate, AccountError, InMemoryTeacherRepository, Teacher
from model.questions import ReviewStatus, migrate_record
from model.quiz import Quiz
from service import AccountService, QuizService
from service.own_questions import OwnQuestionDraft
from storage import JsonQuestionStore

KARIN = Teacher("karin", "Karin")
FIONA = Teacher("fiona", "Fiona")
ADMIN = Teacher.admin()

DRAFT = OwnQuestionDraft(integrand=r"3x^2\cos(x^3)", difficulty=2,
                         scores=(("substitutie-afgeleide", 1.0), ("partiele-integratie", 0.8)),
                         method_hint="Leid $x^3$ af.", primitive=r"\sin(x^3)",
                         primitive_hint="Stel $t = x^3$.")
OTHER = OwnQuestionDraft(r"\frac{1}{x}", 1, (("grondformule", 1.0),))


@pytest.fixture
def service(toolbox, bank, tmp_path):
    return QuizService(toolbox, bank, own_store=JsonQuestionStore(tmp_path / "eigen_vragen.json"))


def ids(questions):
    return {q.id for q in questions}


def pools(service, question_id):
    """(in een gewone quiz?, in een quiz met 'enkel goedgekeurde vragen'?)"""
    quiz = Quiz("T", max_level=5)
    return (question_id in ids(service.quiz_pool(quiz)),
            question_id in ids(service.quiz_pool(quiz.with_changes(approved_only=True))))


# ---------- de quizoptie blijft zoals ze was ----------
def test_new_question_of_a_teacher_is_pending_but_already_in_ordinary_quizzes(service):
    question = service.add_own_question(DRAFT, KARIN)
    own = service.own_question(question.id)
    assert own.owner == "karin" and own.author == "Karin"
    assert own.status is ReviewStatus.PENDING
    assert pools(service, question.id) == (True, False)    # optie uit: ja, optie aan: nee

    service.approve_own_question(question.id, ADMIN)
    assert pools(service, question.id) == (True, True)     # na goedkeuring: overal


def test_rejected_question_is_in_no_quiz_and_the_teacher_sees_why(service):
    question = service.add_own_question(DRAFT, KARIN)
    service.reject_own_question(question.id, ADMIN, "De hint verraadt te veel.")
    assert pools(service, question.id) == (False, False)
    own = service.own_questions(KARIN)[0]
    assert own.status is ReviewStatus.REJECTED and own.review_note == "De hint verraadt te veel."

    # verbeteren: opnieuw te controleren, en weer in gewone quizzen
    service.update_own_question(question.id, DRAFT, KARIN)
    own = service.own_question(question.id)
    assert own.status is ReviewStatus.PENDING and own.review_note == ""
    assert pools(service, question.id) == (True, False)


def test_admin_questions_are_approved_at_once(service):
    question = service.add_own_question(DRAFT, ADMIN)
    assert service.own_question(question.id).status is ReviewStatus.APPROVED
    assert pools(service, question.id) == (True, True)


# ---------- wie mag wat ----------
def test_teacher_only_sees_and_manages_own_questions(service):
    karins = service.add_own_question(DRAFT, KARIN)
    fionas = service.add_own_question(OTHER, FIONA)
    assert ids(service.own_questions(KARIN)) == {karins.id}
    assert ids(service.own_questions(FIONA)) == {fionas.id}
    assert ids(service.own_questions(ADMIN)) == {karins.id, fionas.id}

    for forbidden in (lambda: service.archive_own_question(fionas.id, KARIN),
                      lambda: service.update_own_question(fionas.id, DRAFT, KARIN),
                      lambda: service.own_question_draft(fionas.id, KARIN),
                      lambda: service.approve_own_question(karins.id, KARIN),  # zichzelf goedkeuren
                      lambda: service.reject_own_question(fionas.id, KARIN),
                      lambda: service.review_queue(KARIN),
                      lambda: service.restore_own_question(karins.id, KARIN),
                      lambda: service.purge_own_question(karins.id, KARIN)):
        with pytest.raises(PermissionError):
            forbidden()
    assert service.own_question(fionas.id).archived is False


def test_review_queue_and_editing_by_teacher_and_admin(service):
    question = service.add_own_question(DRAFT, KARIN)
    assert ids(service.review_queue(ADMIN)) == {question.id}
    service.approve_own_question(question.id, ADMIN)
    assert service.review_queue(ADMIN) == ()

    # de beheerder verbetert een tikfout: blijft goedgekeurd, blijft van Karin
    fixed = OwnQuestionDraft(**{**DRAFT.__dict__, "method_hint": "Wat is de afgeleide van $x^3$?"})
    service.update_own_question(question.id, fixed, ADMIN)
    own = service.own_question(question.id)
    assert own.status is ReviewStatus.APPROVED and own.owner == "karin"
    assert service.own_question_draft(question.id, KARIN).method_hint == fixed.method_hint

    # Karin wijzigt haar goedgekeurde vraag: opnieuw te controleren
    service.update_own_question(question.id, DRAFT, KARIN)
    assert service.own_question(question.id).status is ReviewStatus.PENDING


def test_edit_keeps_id_order_and_checks_the_primitive(service):
    first = service.add_own_question(DRAFT, KARIN)
    second = service.add_own_question(OTHER, KARIN)
    with pytest.raises(ValueError, match="klopt niet"):
        service.update_own_question(first.id, OwnQuestionDraft(**{**DRAFT.__dict__, "primitive": r"\cos(x^3)"}), KARIN)
    service.update_own_question(first.id, OwnQuestionDraft(**{**DRAFT.__dict__, "difficulty": 4}), KARIN)
    assert [q.id for q in service.own_questions(KARIN)] == [first.id, second.id]
    assert service.question(first.id).difficulty == 4


# ---------- verwijderen = archiveren ----------
def test_delete_archives_and_admin_can_restore_or_purge(service):
    question = service.add_own_question(DRAFT, KARIN)
    service.archive_own_question(question.id, KARIN)
    assert service.own_questions(KARIN) == () and service.question(question.id) is None
    assert pools(service, question.id) == (False, False)
    assert ids(service.archived_questions(ADMIN)) == {question.id}

    service.restore_own_question(question.id, ADMIN)
    assert ids(service.own_questions(KARIN)) == {question.id}

    with pytest.raises(ValueError, match="Archiveer"):
        service.purge_own_question(question.id, ADMIN)        # eerst archiveren
    service.archive_own_question(question.id, ADMIN)
    service.purge_own_question(question.id, ADMIN)
    assert service.own_questions(ADMIN, include_archived=True) == ()


def test_new_id_never_reuses_an_archived_one(service):
    first = service.add_own_question(DRAFT, KARIN)
    service.archive_own_question(first.id, KARIN)
    second = service.add_own_question(OTHER, KARIN)
    assert second.id != first.id


# ---------- migratie van oude eigen vragen ----------
OLD = {"id": "eigen-001", "integral": r"\int x\,dx", "difficulty": 1, "skill": "method_choice",
       "target_methods": ["grondformule"], "author": "Karin", "status": "goedgekeurd",
       "steps": [{"kind": "method", "prompt": "?", "accepted": [{"method": "grondformule", "quality": 1.0}]}]}


def test_migrate_record():
    migrated = migrate_record(OLD)
    assert migrated["owner"] == "" and migrated["archived"] is False
    assert migrated["status"] == "goedgekeurd" and migrated["author"] == "Karin"
    assert migrate_record(migrated) is None                       # al omgezet: niets te doen
    no_status = {k: v for k, v in OLD.items() if k != "status"}
    assert migrate_record(no_status)["status"] == "goedgekeurd"   # zoals vroeger: meteen bruikbaar
    assert migrate_record({**OLD, "status": "aan te passen"})["status"] == "afgewezen"


def test_service_migrates_old_questions_once(toolbox, bank, tmp_path):
    path = tmp_path / "eigen_vragen.json"
    path.write_text(json.dumps({"questions": [OLD]}), encoding="utf-8")
    service = QuizService(toolbox, bank, own_store=JsonQuestionStore(path))
    assert service.migrate_own_questions() == 1
    assert service.migrate_own_questions() == 0
    stored = json.loads(path.read_text(encoding="utf-8"))["questions"][0]
    assert stored["owner"] == "" and stored["archived"] is False

    # zonder eigenaar: blijft in quizzen, enkel de beheerder beheert ze
    assert pools(service, "eigen-001") == (True, True)
    assert service.own_questions(KARIN) == ()
    service.set_owner("eigen-001", KARIN, ADMIN)
    assert ids(service.own_questions(KARIN)) == {"eigen-001"}


def test_from_data_folder_migrates(tmp_path):
    import shutil
    from tests.conftest import DATA
    for name in ("methods.json", "questions.json"):
        shutil.copy(DATA / name, tmp_path / name)
    (tmp_path / "eigen_vragen.json").write_text(json.dumps({"questions": [OLD]}), encoding="utf-8")
    QuizService.from_data_folder(tmp_path)
    assert json.loads((tmp_path / "eigen_vragen.json").read_text())["questions"][0]["owner"] == ""


# ---------- bewaren en terugzetten ----------
def test_teacher_exports_only_own_and_import_is_pending(service, toolbox, bank, tmp_path):
    service.add_own_question(DRAFT, KARIN)
    service.add_own_question(OTHER, FIONA)
    service.approve_own_question(service.own_questions(KARIN)[0].id, ADMIN)
    assert len(json.loads(service.export_own_questions(KARIN))["questions"]) == 1
    everything = service.export_own_questions(ADMIN)
    assert len(json.loads(everything)["questions"]) == 2

    fresh = QuizService(toolbox, bank, own_store=JsonQuestionStore(tmp_path / "ander.json"))
    fresh.import_own_questions(everything, FIONA)          # een leraar kan zichzelf niet goedkeuren
    assert {(q.owner, q.status) for q in fresh.own_questions()} == {("fiona", ReviewStatus.PENDING)}

    backup = QuizService(toolbox, bank, own_store=JsonQuestionStore(tmp_path / "backup.json"))
    backup.import_own_questions(everything, ADMIN)         # beheerder: back-up zoals hij was
    assert {(q.owner, q.status) for q in backup.own_questions()} == {
        ("karin", ReviewStatus.APPROVED), ("fiona", ReviewStatus.PENDING)}


# ---------- formulier terug invullen ----------
def test_draft_round_trip():
    record = DRAFT.to_record("eigen-009")
    assert OwnQuestionDraft.from_record(record) == DRAFT
    only_method = OTHER.to_record("eigen-010")
    assert OwnQuestionDraft.from_record(only_method) == OTHER
    multiple_choice = {**record, "steps": [{"kind": "multiple_choice"}]}
    assert OwnQuestionDraft.from_record(multiple_choice) is None


# ---------- quizzen hebben een eigenaar ----------
def test_quiz_belongs_to_its_maker(service):
    quiz = service.save_quiz(Quiz("6wea", "Toets"), KARIN)
    assert quiz.owner == "karin"
    assert service.save_quiz(quiz.with_changes(title="Nieuw", owner=""), KARIN).owner == "karin"  # blijft
    assert [q.code for q in service.quizzes(KARIN)] == ["6WEA"]
    assert service.quizzes(FIONA) == []
    assert service.can_manage_class("6wea", KARIN) and not service.can_manage_class("6WEA", FIONA)
    assert service.can_manage_class("VRIJ", FIONA)            # zonder quiz: van niemand

    for forbidden in (lambda: service.save_quiz(Quiz("6WEA", "Overschreven"), FIONA),
                      lambda: service.delete_quiz("6WEA", FIONA),
                      lambda: service.clear_class("6WEA", FIONA),
                      lambda: service.set_quiz_owner("6WEA", FIONA, KARIN)):
        with pytest.raises(PermissionError):
            forbidden()
    assert service.quiz("6WEA").title == "Nieuw"

    with pytest.raises(ValueError):                           # andermans quiz kopiëren kan niet
        service.copy_quiz("6WEA", "6WEB", FIONA)
    copy = service.copy_quiz("6WEA", "6WEB", KARIN)
    assert copy.owner == "karin" and copy.title == "Nieuw"

    service.delete_quiz("6WEA", ADMIN)                        # de beheerder mag alles
    assert service.quiz("6WEA") is None


def test_old_quiz_without_owner_is_for_the_admin(service):
    service.save_quiz(Quiz("OUD"))                            # zoals vóór stap 8: geen eigenaar
    assert service.quiz("OUD").owner == ""
    assert not service.can_manage_class("OUD", KARIN)
    service.set_quiz_owner("OUD", KARIN, ADMIN)
    assert service.can_manage_class("OUD", KARIN)
    assert Quiz.from_dict({"code": "X"}).owner == ""          # oude JSON zonder 'owner'


# ---------- toegang en zelf registreren ----------
def test_access_gate():
    door = AccessGate("voor-leraren", "enkel-ik")
    assert door.check("voor-leraren") is Access.TEACHER
    assert door.check(" enkel-ik ") is Access.ADMIN
    assert door.check("fout") is Access.NONE and door.check("") is Access.NONE
    assert not AccessGate(None).is_configured
    assert AccessGate("x").check("") is Access.NONE           # zonder beheerderswachtwoord geen beheerder


@pytest.fixture
def accounts():
    now = [0.0]
    service = AccountService(InMemoryTeacherRepository(), clock=lambda: now[0])
    service.now = now
    return service


def test_register_and_login(accounts):
    an = accounts.register("  An   Peeters ", "1234", "1234")
    assert an == Teacher("an peeters", "An Peeters")
    assert accounts.login("an peeters", "1234") == an         # hoofdletters en spaties tellen niet
    assert accounts.login("AN PEETERS", "1234") == an
    with pytest.raises(AccountError, match="klopt niet"):
        accounts.login("An Peeters", "4321")
    with pytest.raises(AccountError, match="klopt niet"):
        accounts.login("Niemand", "1234")
    with pytest.raises(AccountError, match="al een leraar"):
        accounts.register("an peeters", "9999", "9999")       # naam bezet
    assert [t.name for t in accounts.teachers()] == ["An Peeters"]


@pytest.mark.parametrize("name, pin, again, message", [
    ("A", "1234", "1234", "naam"),
    ("Beheerder", "1234", "1234", "voorbehouden"),
    ("An", "12", "12", "minstens"),
    ("An", "1234", "1243", "niet gelijk"),
])
def test_bad_registrations(accounts, name, pin, again, message):
    with pytest.raises(AccountError, match=message):
        accounts.register(name, pin, again)


def test_pin_is_not_stored(accounts):
    accounts.register("An", "geheim-1234", "geheim-1234")
    record = accounts.records()[0]
    assert "geheim" not in record.pin_hash and len(record.salt) == 32


def test_too_many_wrong_pins_locks_for_a_minute(accounts):
    accounts.register("An", "1234", "1234")
    for _ in range(5):
        with pytest.raises(AccountError, match="klopt niet"):
            accounts.login("An", "0000")
    with pytest.raises(AccountError, match="Te veel"):
        accounts.login("An", "1234")                           # ook de juiste pincode wacht
    accounts.now[0] += 61
    assert accounts.login("An", "1234").name == "An"


def test_admin_resets_a_forgotten_pin(accounts):
    accounts.register("An", "1234", "1234")
    with pytest.raises(PermissionError):
        accounts.reset_pin("an", "5678", KARIN)
    accounts.reset_pin("an", "5678", ADMIN)
    assert accounts.login("An", "5678").username == "an"


def test_can_manage():
    assert KARIN.can_manage("karin") and not KARIN.can_manage("fiona")
    assert not KARIN.can_manage("")                         # zonder eigenaar: enkel de beheerder
    assert ADMIN.can_manage("fiona") and ADMIN.can_manage("")


# ---------- score per methode (stap 9) ----------
def test_scores_per_method():
    draft = OwnQuestionDraft(r"\frac{1}{x}", 1, (("partiele-integratie", 0.5), ("grondformule", 1.0),
                                                ("substitutie-afgeleide", 1.0)))
    accepted = draft.to_record("eigen-001")["steps"][0]["accepted"]
    assert [(a["method"], a["quality"]) for a in accepted] == [
        ("grondformule", 1.0), ("substitutie-afgeleide", 1.0), ("partiele-integratie", 0.5)]
    assert "feedback" not in accepted[0] and accepted[2]["feedback"]
    record = draft.to_record("eigen-001")
    assert record["target_methods"] == ["grondformule", "substitutie-afgeleide"]
    assert OwnQuestionDraft.from_record(record).ordered_scores() == draft.ordered_scores()


@pytest.mark.parametrize("scores, message", [
    ((), "minstens één methode"),
    ((("grondformule", 0.8),), "volle score"),
    ((("grondformule", 1.0), ("grondformule", 0.5)), "één keer"),
    ((("grondformule", 1.0), ("carnot", 0.0)), "tussen"),
])
def test_bad_scores(scores, message):
    with pytest.raises(ValueError, match=message):
        OwnQuestionDraft("x", 1, scores).to_record("eigen-001")


def test_two_full_score_methods_both_get_full_points(service):
    from model.questions import Response
    draft = OwnQuestionDraft(r"\frac{1}{x}", 1, (("grondformule", 1.0), ("substitutie-afgeleide", 1.0),
                                                ("partiele-integratie", 0.6)))
    question = service.add_own_question(draft, ADMIN)
    step = question.steps()[0]
    assert step.grade(Response("grondformule")).score == 1.0
    assert step.grade(Response("substitutie-afgeleide")).score == 1.0
    assert step.grade(Response("partiele-integratie")).score == pytest.approx(0.6)


# ---------- controleren zoals in beheer.py (stap 9) ----------
def test_review_source_for_own_questions(service):
    from service.own_review import OwnQuestionReviewSource
    from service.question_bank_editor import QuestionBankEditor
    from service.review import ReviewSource
    assert issubclass(QuestionBankEditor, ReviewSource)       # beheer.py en het lerarenscherm: zelfde scherm

    with pytest.raises(PermissionError):
        OwnQuestionReviewSource(service, KARIN)
    source = OwnQuestionReviewSource(service, ADMIN)
    first = service.add_own_question(DRAFT, KARIN)
    second = service.add_own_question(OTHER, FIONA)
    assert source.ids() == [first.id, second.id]
    assert source.statuses()[0] == "te controleren"
    assert source.status(first.id) == "te controleren"
    assert [c.correct for c in source.check(source.get(first.id))] == [True]

    source.approve(first.id)
    assert source.status(first.id) == "goedgekeurd"
    source.send_back(second.id, "Typfout in de hint.")
    assert source.status(second.id) == "afgewezen" and source.note(second.id) == "Typfout in de hint."

    record = source.get(first.id)
    record["difficulty"] = 5
    record["owner"] = "fiona"                                 # eigenaar en status wijzig je niet via JSON
    record["status"] = "afgewezen"
    source.update(first.id, record)
    own = service.own_question(first.id)
    assert own.question.difficulty == 5 and own.owner == "karin" and own.status is ReviewStatus.APPROVED
    with pytest.raises(ValueError):
        source.update(first.id, {**record, "id": "eigen-999"})

    source.remove(first.id)                                   # = archiveren
    assert source.ids() == [second.id]
    assert ids(service.archived_questions(ADMIN)) == {first.id}


# ---------- feedback bij een lagere score (stap 10) ----------
def test_feedback_for_a_lower_score_reaches_the_student(service):
    from model.questions import Response
    draft = OwnQuestionDraft(r"\frac{1}{x}", 1, (("grondformule", 1.0), ("partiele-integratie", 0.5)),
                             feedback=(("partiele-integratie", "Kan, maar het is een grondintegraal."),))
    record = draft.to_record("eigen-001")
    assert record["steps"][0]["accepted"][1]["feedback"] == "Kan, maar het is een grondintegraal."
    assert OwnQuestionDraft.from_record(record) == draft

    question = service.add_own_question(draft, KARIN)
    evaluation = question.steps()[0].grade(Response("partiele-integratie"))
    assert evaluation.score == pytest.approx(0.5)
    assert evaluation.feedback.startswith("Kan, maar het is een grondintegraal.")


def test_empty_feedback_uses_the_standard_text():
    from service.own_questions import SLOWER_FEEDBACK
    draft = OwnQuestionDraft("x", 1, (("grondformule", 1.0), ("carnot", 0.8)), feedback=(("carnot", "  "),))
    assert draft.to_record("eigen-001")["steps"][0]["accepted"][1]["feedback"] == SLOWER_FEEDBACK
