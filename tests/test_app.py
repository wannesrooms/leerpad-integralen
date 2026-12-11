"""Rooktest voor het scherm: draait app.py zonder browser (Streamlit AppTest)."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

# Ruim: de eerste run leest de vragenbank in (op Windows soms > 30 s). Een time-out
# is enkel een bovengrens; een geslaagde run wacht nooit zo lang.
TIMEOUT = 180

from model.questions import ExpressionStep, MethodStep, MultipleChoiceStep

APP = str(Path(__file__).resolve().parent.parent / "app.py")


def radio(at, label):
    return next(r for r in at.radio if r.label == label)


def start(name="Lien", length=5, methods_only=False):
    at = AppTest.from_file(APP, default_timeout=TIMEOUT).run()
    at.text_input[0].set_value(name)
    radio(at, "Aantal vragen").set_value(length)
    radio(at, "Wat wil je oefenen?").set_value(methods_only)
    at.button[0].click().run()  # 'Start'
    return at


def button(at, label):
    return next(b for b in at.button if b.label == label)


def test_app_starts_on_start_screen():
    at = AppTest.from_file(APP, default_timeout=TIMEOUT).run()
    assert not at.exception
    assert "Leerpad integralen" in at.markdown[1].value  # de gekleurde kopbalk
    assert radio(at, "Aantal vragen").options == ["5", "10", "20", "30", "zelf kiezen", "∞ oneindig"]


def test_own_number_of_questions():
    at = AppTest.from_file(APP, default_timeout=TIMEOUT).run()
    at.text_input[0].set_value("Lien")
    radio(at, "Aantal vragen").set_value("zelf").run()
    next(n for n in at.number_input if n.label == "Hoeveel vragen?").set_value(7).run()
    at.button[0].click().run()
    assert at.session_state["quiz_session"].length == 7


def answer_current_step_correctly(at):
    """Kijkt in de sessie welke stap er staat en vult het juiste antwoord in."""
    step = at.session_state["quiz_session"].current_step()
    if isinstance(step, MultipleChoiceStep):
        at.radio[0].set_value(next(i for i, o in enumerate(step.options) if o.score == 1.0)).run()
    elif isinstance(step, MethodStep):
        at.selectbox[0].set_value(step.best().method_id).run()
    else:
        at.text_input[0].set_value(step.expected.latex()).run()
    button(at, "Controleer").click().run()
    assert at.success                                    # groene feedback
    button(at, "Volgende").click().run()


def test_full_adaptive_path_of_five_questions():
    at = start(length=5)  # standaard: adaptief
    assert at.sidebar.metric[0].value == "1 / 5"
    while not at.session_state["quiz_session"].is_finished():
        answer_current_step_correctly(at)
    assert not at.exception
    assert "Gemiddelde score: 1.00" in at.success[0].value
    level = at.session_state["student_profile"].level
    assert at.sidebar.metric[0].value == f"{level} / 5"


def test_methods_only_never_asks_a_primitive():
    at = start(length=5, methods_only=True)
    while not at.session_state["quiz_session"].is_finished():
        assert not isinstance(at.session_state["quiz_session"].current_step(), ExpressionStep)
        answer_current_step_correctly(at)
    assert not at.exception


def test_endless_keeps_going_until_the_student_stops():
    at = start(length="∞")
    session = at.session_state["quiz_session"]
    assert session.is_endless()
    for _ in range(6):
        answer_current_step_correctly(at)
    assert not session.is_finished()
    button(at, "Stoppen en resultaat bekijken").click().run()
    assert session.is_finished()
    assert "Klaar, Lien!" in at.success[0].value


def test_keyboard_buttons_fill_the_answer_field():
    at = start(length=5)
    session = at.session_state["quiz_session"]
    while not isinstance(session.current_step(), ExpressionStep):  # naar een primitieve-stap
        answer_current_step_correctly(at)
    button(at, "$\\sin$").click().run()
    assert at.text_input[0].value == "sin("
    at.text_input[0].set_value(at.text_input[0].value + "2x").run()
    button(at, "$\\square^2$").click().run()
    assert at.text_input[0].value == "sin(2x^2"
    button(at, "⌫").click().run()
    assert at.text_input[0].value == "sin(2x"
    assert not at.exception  # 'sin(2x' wordt gelezen als sin(2x): haakje automatisch gesloten


def test_missing_name_shows_error():
    at = start(name="")
    assert at.error[0].value == "Vul je naam in."
