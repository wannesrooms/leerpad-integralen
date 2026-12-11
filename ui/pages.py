"""De twee pagina's van de app. app.py kiest ertussen met st.navigation.

- quiz (standaard, https://<jouw-app>.streamlit.app/)        voor leerlingen
- leraar (https://<jouw-app>.streamlit.app/leraar)          voor leraren, met wachtwoord
"""

from __future__ import annotations

import streamlit as st

from ui.app_setup import build_service, storage
from ui.student_controller import StudentController
from ui.student_view import StudentView
from ui.teacher_controller import TeacherController
from ui.teacher_login import logout_button, teacher_logged_in
from ui.teacher_view import TeacherView
from ui.theme import apply_theme


def student_page() -> None:
    st.set_page_config(page_title="Leerpad integralen", page_icon="∫", layout="centered")
    apply_theme()
    StudentView(StudentController(build_service(), st.session_state)).render()


def teacher_page() -> None:
    st.set_page_config(page_title="Lerarenscherm", page_icon="📊", layout="wide")
    apply_theme(max_width=None)
    if not teacher_logged_in():
        return
    TeacherView(TeacherController(build_service(), st.session_state)).render()
    st.sidebar.caption(f"Gegevens: {storage().description()}")
    logout_button()
