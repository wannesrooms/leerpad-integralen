"""Enkel het lerarenscherm, apart (zoals vroeger). Niet meer nodig: gebruik
    streamlit run app.py      en ga naar http://localhost:8501/leraar

Dit bestand blijft voor wie het gewend is en voor de tests (tests/test_teacher_app.py):
    streamlit run leraar.py --server.port 8503
Online wordt het niet gebruikt (daar is app.py het enige startbestand).
"""

from ui.app_setup import use_local_time
from ui.pages import teacher_page

use_local_time()
teacher_page()
