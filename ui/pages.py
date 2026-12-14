"""De twee pagina's van de app. app.py kiest ertussen met st.navigation.

- quiz (standaard, https://<jouw-app>.streamlit.app/)        voor leerlingen
- methoden (https://<jouw-app>.streamlit.app/methoden)      uitleg bij alle methoden, voor iedereen
- leraar (https://<jouw-app>.streamlit.app/leraar)          voor leraren: algemeen wachtwoord + eigen naam en pincode
"""

from __future__ import annotations

import streamlit as st

from ui.app_setup import build_accounts, build_method_guides, build_service, storage
from ui.help_view import MethodsHelpView
from ui.student_controller import StudentController
from ui.student_view import StudentView
from ui.teacher_controller import TeacherController
from ui.teacher_login import account_sidebar, current_teacher
from ui.teacher_view import TeacherView
from ui.theme import apply_theme


def student_page() -> None:
    st.set_page_config(page_title="Leerpad integralen", page_icon="∫", layout="centered")
    apply_theme()
    StudentView(StudentController(build_service(), st.session_state)).render()


def teacher_page() -> None:
    st.set_page_config(page_title="Lerarenscherm", page_icon="📊", layout="wide")
    apply_theme(max_width=None)
    if (teacher := current_teacher()) is None:
        return
    TeacherView(TeacherController(build_service(), st.session_state, teacher, build_accounts())).render()
    st.sidebar.caption(f"Gegevens: {storage().description()}")
    account_sidebar(teacher)


def help_page() -> None:
    st.set_page_config(page_title="Methoden", page_icon="📘", layout="centered")
    apply_theme()
    MethodsHelpView(build_service().catalog(), build_method_guides()).render()
