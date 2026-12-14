"""Leerpad integralen: één app met twee pagina's.

Lokaal starten in de Terminal van PyCharm:   streamlit run app.py
    leerlingen: http://localhost:8501/
    methoden:   http://localhost:8501/methoden (uitleg bij alle methoden)
    leraren:    http://localhost:8501/leraar   (lokaal zonder wachtwoord)
Online (Streamlit Community Cloud) is dit bestand het 'main file'; zie HANDLEIDING_ONLINE.md.

app.py bouwt zelf niets: ui/pages.py zet per pagina de onderdelen in elkaar (MVC):
QuizService (facade/model) -> StudentController/TeacherController -> StudentView/TeacherView.
De navigatie is verborgen, zodat leerlingen enkel de quiz zien; leraren gebruiken /leraar.
"""

import streamlit as st

from ui.app_setup import use_local_time
from ui.pages import help_page, student_page, teacher_page

use_local_time()
page = st.navigation(
    [
        st.Page(student_page, title="Quiz", icon="🧮", url_path="quiz", default=True),
        st.Page(help_page, title="Methoden", icon="📘", url_path="methoden"),
        st.Page(teacher_page, title="Lerarenscherm", icon="📊", url_path="leraar"),
    ],
    position="hidden",
)
page.run()
