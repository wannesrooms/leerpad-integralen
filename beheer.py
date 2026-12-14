"""Beheerscherm voor de vragenbank: enkel voor jezelf, niet voor leerlingen of leraren.

Starten in een tweede Terminal van PyCharm (de site mag ondertussen blijven draaien):
    streamlit run beheer.py --server.port 8502

Per vraag zie je de integraal, alle stappen, hints en verwachte antwoorden,
met een automatische controle (✓/✗). Je kunt de vraag aanpassen (JSON),
goedkeuren, als 'aan te passen' markeren of verwijderen. Elke wijziging
wordt meteen in data/questions.json bewaard; bij de eerste wijziging komt er
een reservekopie data/questions.json.bak.

Het scherm zelf staat in ui/review_screen.py: het lerarenscherm gebruikt hetzelfde
scherm om de eigen vragen van leraren te controleren.

Let op: de site (app.py) leest de vragen één keer in. Na wijzigingen: in de
site rechtsboven op ⋮ > Clear cache klikken, of de site herstarten.
"""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from model.methods import load_catalog
from service.question_bank_editor import QuestionBankEditor
from ui.review_screen import ReviewScreen

DATA = Path(__file__).resolve().parent / "data"


def editor() -> QuestionBankEditor:
    """Eén editor per browsersessie (houdt de reservekopie bij)."""
    if "beheer_editor" not in st.session_state:
        catalog = load_catalog(DATA / "methods.json")
        st.session_state["beheer_editor"] = QuestionBankEditor(DATA / "questions.json", catalog)
    return st.session_state["beheer_editor"]


st.set_page_config(page_title="Beheer vragenbank", page_icon="🛠", layout="wide")
st.title("Beheer vragenbank")
if st.sidebar.button("Opnieuw inlezen van schijf"):
    st.session_state.pop("beheer_editor", None)
    st.rerun()
# hetzelfde scherm als 'Controleren' in het lerarenscherm (ui/review_screen.py)
ReviewScreen(editor(), key="beheer").render(filters=st.sidebar)
