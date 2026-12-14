"""Rooktests voor het lerarenscherm (leraar.py) en de samenwerking met app.py."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

# Ruim: de eerste run leest de vragenbank in (op Windows soms > 30 s). Een time-out
# is enkel een bovengrens; een geslaagde run wacht nooit zo lang.
TIMEOUT = 180

ROOT = Path(__file__).resolve().parent.parent
CODE = "TEST-KLAS"
QUIZ_CODE = "TEST-QUIZ"


def by_label(widgets, label):
    return next(w for w in widgets if w.label == label)


def teacher_app(code):
    teacher = AppTest.from_file(str(ROOT / "leraar.py"), default_timeout=TIMEOUT)
    teacher.secrets["leraar"] = {"wachtwoord": "voor-leraren"}
    teacher.secrets["beheerder"] = {"wachtwoord": "enkel-ik"}
    teacher.run()
    assert not teacher.exception
    teacher.text_input[0].set_value("enkel-ik")           # zoals online: als beheerder inloggen
    teacher.button[0].click().run()
    teacher.sidebar.text_input[0].set_value(code).run()
    assert not teacher.exception
    return teacher


def test_teacher_sees_a_student_that_started_with_a_class_code():
    student = AppTest.from_file(str(ROOT / "app.py"), default_timeout=TIMEOUT).run()
    student.text_input[0].set_value("Testleerling")
    student.text_input[1].set_value(CODE)
    student.button[0].click().run()
    assert not student.exception

    teacher = teacher_app(CODE)
    assert teacher.metric[0].value == "1"                     # 1 leerling
    assert "Testleerling" in teacher.dataframe[0].value["Leerling"].tolist()

    # opruimen, zodat de test geen sporen nalaat in data/resultaten.sqlite
    by_label(teacher.checkbox, "Ja, wis alle resultaten van deze klascode").check().run()
    by_label(teacher.button, "Wissen").click().run()
    assert any("Nog niemand gestart" in i.value for i in teacher.info)


def test_teacher_saves_a_quiz_and_student_gets_it():
    teacher = teacher_app(QUIZ_CODE)
    by_label(teacher.text_input, "Titel (zien de leerlingen)").set_value("Testquiz").run()
    by_label(teacher.radio, "Aantal vragen").set_value(5).run()
    by_label(teacher.slider, "Niveau").set_value((2, 3)).run()
    by_label(teacher.button, "Quiz bewaren").click().run()
    assert not teacher.exception
    assert any("bewaard" in t.value for t in teacher.toast)

    try:
        student = AppTest.from_file(str(ROOT / "app.py"), default_timeout=TIMEOUT).run()
        student.text_input[0].set_value("Testleerling")
        student.text_input[1].set_value(QUIZ_CODE.lower()).run()
        assert "Aantal vragen" not in [r.label for r in student.radio]  # de leraar beslist
        assert any("Testquiz" in i.value for i in student.info)
        student.button[0].click().run()
        assert not student.exception
        session = student.session_state["quiz_session"]
        assert session.length == 5                                # de quiz beslist
        assert 2 <= session.current_question().difficulty <= 3
        assert any("Testquiz" in m.value for m in student.markdown)
    finally:
        teacher.run()
        by_label(teacher.button, "Quiz verwijderen").click().run()
        if "Wissen" in [b.label for b in teacher.button]:
            by_label(teacher.checkbox, "Ja, wis alle resultaten van deze klascode").check().run()
            by_label(teacher.button, "Wissen").click().run()
    assert not teacher.exception

