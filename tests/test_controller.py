"""Tests voor de StudentController, zonder Streamlit: de toestand is een gewone dict."""

from ui.student_controller import StudentController
from ui.teacher_controller import TeacherController
from model.questions import MethodStep, MultipleChoiceStep


def correct_answer(step):
    """De eerste vraag is willekeurig (stap 6): kies het juiste antwoord voor elk soort stap."""
    if isinstance(step, MultipleChoiceStep):
        return next(i for i, option in enumerate(step.options) if option.score == 1.0)
    if isinstance(step, MethodStep):
        return step.best().method_id
    return step.expected.latex()

def test_start_answer_next_and_stop(service):
    state = {}
    controller = StudentController(service, state)
    assert controller.session() is None

    controller.handle_start("Lien", "vast", 3)
    session = controller.session()
    assert session.length == 3 and session.student == "Lien"

    controller.handle_hint()
    controller.handle_answer(0)
    controller.handle_next()
    assert session.question_number() == 2

    controller.handle_stop()
    assert controller.session() is None


def test_profile_listens_and_survives_a_new_quiz(service):
    controller = StudentController(service, {})
    controller.handle_start("Lien", "adaptief", 3)
    session = controller.session()
    first = session.current_question()
    while session.current_question() is first:      # de hele eerste oefening juist
        controller.handle_answer(correct_answer(session.current_step()))
        controller.handle_next()
    profile = controller.profile()
    assert profile.good_streak == 1

    controller.handle_stop()
    controller.handle_start("Lien", "adaptief", 3)
    assert controller.profile() is profile           # zelfde naam: zelfde profiel

    controller.handle_start("Jonas", "adaptief", 3)
    assert controller.profile() is not profile       # andere naam: nieuw profiel


def test_empty_name_gives_error_instead_of_crash(service):
    controller = StudentController(service, {})
    controller.handle_start("   ", "vast", 3)
    assert controller.session() is None
    assert controller.start_error() == "Vul je naam in."


def test_endless_session_and_finish(service):
    controller = StudentController(service, {})
    controller.handle_start("Lien", "willekeurig", None)
    session = controller.session()
    assert session.is_endless() and session.length is None
    controller.handle_finish()
    assert session.is_finished()


def test_teacher_sees_student_with_class_code(service):
    student = StudentController(service, {})
    student.handle_start("Mira", "vast", 3, class_code=" 6wea ")
    student.handle_answer(0)
    teacher = TeacherController(service, {})
    teacher.handle_select("6WEA")
    rows = teacher.overview()
    assert [r.student for r in rows] == ["Mira"]
    assert rows[0].steps_answered == 1
    assert "6WEA" in teacher.class_codes()


def test_without_class_code_nothing_is_shared(service):
    student = StudentController(service, {})
    student.handle_start("Geheim", "vast", 3)
    student.handle_answer(0)
    assert "OEFENEN" not in service.class_codes() and "oefenen" not in service.class_codes()
