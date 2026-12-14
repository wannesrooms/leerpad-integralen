"""Het lerarenscherm zoals online: algemeen wachtwoord, daarna naam en pincode (of beheerder).

Lokaal zonder secrets: zie test_teacher_app.py. Deze tests registreren een leraar in
data/resultaten.sqlite met een naam die met 'Testleraar' begint en ruimen die daarna op.
"""

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

TIMEOUT = 180
ROOT = Path(__file__).resolve().parent.parent
TEACHER = str(ROOT / "leraar.py")
SECRETS = {"leraar": {"wachtwoord": "voor-leraren"}, "beheerder": {"wachtwoord": "enkel-ik"}}


@pytest.fixture(autouse=True)
def cleanup():
    yield
    with closing(sqlite3.connect(ROOT / "data" / "resultaten.sqlite")) as db, db:
        db.execute("DELETE FROM teachers WHERE username LIKE 'testleraar%'")


def teacher_page(password):
    at = AppTest.from_file(TEACHER, default_timeout=TIMEOUT)
    for section, values in SECRETS.items():
        at.secrets[section] = values
    at.run()
    assert not at.exception
    assert not at.sidebar.text_input                      # nog geen klaskeuze te zien
    at.text_input[0].set_value(password)
    at.button[0].click().run()
    assert not at.exception
    return at


def by_label(widgets, label):
    return next(w for w in widgets if w.label == label)


def test_wrong_shared_password_is_refused():
    at = teacher_page("fout")
    assert any("Fout wachtwoord" in e.value for e in at.error)
    assert not at.sidebar.text_input


def test_teacher_registers_then_logs_in_again():
    at = teacher_page("voor-leraren")
    assert not at.sidebar.text_input                      # nog naam en pincode nodig
    by_label(at.text_input, "Naam (zien de andere leraren)").set_value("Testleraar An")
    by_label(at.text_input, "Kies een pincode (minstens 4 tekens)").set_value("1234")
    by_label(at.text_input, "Pincode nog eens").set_value("1234")
    by_label(at.button, "Registreren").click().run()
    assert not at.exception
    assert at.sidebar.text_input[0].label == "Klascode"   # binnen
    assert any("Testleraar An" in c.value and "(leraar)" in c.value for c in at.sidebar.caption)
    assert any(s.value.startswith("Mijn vragen") for s in at.subheader)
    assert not any("Te controleren" in t.label for t in at.tabs)
    assert not any("Leraren" in t.label for t in at.tabs)

    again = teacher_page("voor-leraren")                  # andere browser: opnieuw inloggen
    by_label(again.text_input, "Naam").set_value("testleraar an")
    by_label(again.text_input, "Pincode").set_value("4321")
    by_label(again.button, "Inloggen").click().run()
    assert any("klopt niet" in e.value for e in again.error)
    by_label(again.text_input, "Pincode").set_value("1234")
    by_label(again.button, "Inloggen").click().run()
    assert again.sidebar.text_input[0].label == "Klascode"


def test_admin_password_gives_the_admin_screen():
    at = teacher_page("enkel-ik")
    assert any("(beheerder)" in c.value for c in at.sidebar.caption)
    labels = [t.label for t in at.tabs]
    assert any("Controleren" in label for label in labels)
    assert any("Leraren" in label for label in labels)


def test_manual_download_on_login_screen():
    at = AppTest.from_file(TEACHER, default_timeout=TIMEOUT)
    for section, values in SECRETS.items():
        at.secrets[section] = values
    at.run()
    assert not at.exception
    assert any(w.proto.label.startswith("📄 Handleiding") for w in at.get("download_button"))


def test_lower_score_shows_a_feedback_field():
    """Stap 10: een methode onder 100% zetten gaf online een NameError (SLOWER_FEEDBACK)."""
    at = teacher_page("voor-leraren")
    by_label(at.text_input, "Naam (zien de andere leraren)").set_value("Testleraar Bo")
    by_label(at.text_input, "Kies een pincode (minstens 4 tekens)").set_value("1234")
    by_label(at.text_input, "Pincode nog eens").set_value("1234")
    by_label(at.button, "Registreren").click().run()
    by_label(at.text_input, "Functie onder het integraalteken (LaTeX)").set_value(r"x e^{x}").run()
    by_label(at.multiselect, "Aanvaarde methoden").select("partiele-integratie").select("herschrijven").run()
    assert not at.exception
    slider = next(s for s in at.slider if s.label.startswith("Score voor") and "Herschrijven" in s.label)
    slider.set_value(60).run()
    assert not at.exception
    field = next(t for t in at.text_input if t.label.startswith("Feedback als de leerling"))
    assert field.value == "Dit werkt ook, maar er is een snellere methode."
    assert any(w.proto.label.startswith("📄 Handleiding") for w in at.sidebar.get("download_button"))
