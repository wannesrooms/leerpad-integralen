"""beheer.py gebruikt nu het gedeelde controlescherm (ui/review_screen.py)."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent


def test_beheer_opens_with_the_review_screen():
    at = AppTest.from_file(str(ROOT / "beheer.py"), default_timeout=180).run()
    assert not at.exception
    labels = [b.label for b in at.button]
    assert "✅ Goedkeuren" in labels and "Volgende ▶" in labels
    assert at.sidebar.multiselect[0].label == "Status"
    first = at.selectbox(key="beheer-pick").value
    at.button(key="beheer-next").click().run()             # bladeren verandert de gekozen vraag
    assert not at.exception
    assert at.selectbox(key="beheer-pick").value != first or len(at.selectbox(key="beheer-pick").options) == 1
