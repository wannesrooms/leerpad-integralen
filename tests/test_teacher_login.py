"""Het lerarenscherm met een wachtwoord (zoals online). Lokaal zonder wachtwoord: zie test_teacher_app.py."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

TIMEOUT = 180
TEACHER = str(Path(__file__).resolve().parent.parent / "leraar.py")


def test_teacher_page_asks_password(monkeypatch):
    monkeypatch.setenv("LEERPAD_LERAAR_WACHTWOORD", "geheim123")
    at = AppTest.from_file(TEACHER, default_timeout=TIMEOUT).run()
    assert not at.exception
    assert not at.sidebar.text_input                      # nog geen klaskeuze te zien
    at.text_input[0].set_value("fout")
    at.button[0].click().run()
    assert any("Fout wachtwoord" in e.value for e in at.error)

    at.text_input[0].set_value("geheim123")
    at.button[0].click().run()
    assert not at.exception
    assert at.sidebar.text_input[0].label == "Klascode"   # binnen
    assert "Uitloggen" in [b.label for b in at.sidebar.button]
