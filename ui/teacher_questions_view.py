"""View (MVC) voor de leraar: eigen vragen toevoegen en beheren.

Eigen vragen komen in data/eigen_vragen.json (online: in de databank), niet in jouw
vragenbank, en doen meteen mee, ook bij de leerlingen (de app leest ze opnieuw in als ze veranderen).
"""

from __future__ import annotations

import streamlit as st

from service.own_questions import OwnQuestionDraft
from ui.teacher_controller import TeacherController

FORM_KEY = "own_form_round"
IMPORT_KEY = "own_import_round"  # telt op na elke toevoeging: zo worden de velden leeg


class OwnQuestionsView:
    def __init__(self, controller: TeacherController) -> None:
        self._controller = controller

    def render(self) -> None:
        left, right = st.columns([3, 2], gap="large")
        with left:
            self._render_form()
        with right:
            self._render_backup()
            self._render_list()

    def _render_backup(self) -> None:
        """Alle eigen vragen als tekst bewaren, en later (of op een andere pc) terugzetten."""
        with st.expander("💾 Eigen vragen bewaren of terugzetten"):
            st.caption("Eigen vragen blijven bewaard en kun je in elke klas gebruiken. Wil je ze "
                       "meenemen naar een andere computer of delen met een collega? Download ze "
                       "als tekstbestand, of kopieer de tekst hieronder.")
            text = self._controller.export_own_questions()
            st.download_button("Download als tekstbestand", text, file_name="eigen_vragen.txt",
                               mime="text/plain", icon="⬇️",
                               disabled=not self._controller.own_questions())
            if self._controller.own_questions():
                st.code(text, language="json", height=160)  # rechtsboven staat een kopieerknop

            st.markdown("**Terugzetten**")
            round_ = st.session_state.get(IMPORT_KEY, 0)
            upload = st.file_uploader("Tekstbestand", type=["txt", "json"], key=f"imp-file-{round_}")
            pasted = st.text_area("... of plak de tekst hier", height=100, key=f"imp-text-{round_}")
            source = upload.getvalue().decode("utf-8") if upload is not None else pasted
            if st.button("Vragen toevoegen", icon="📥", key="imp-go", disabled=not source.strip()):
                self._controller.handle_import_own_questions(source)
                st.session_state[IMPORT_KEY] = round_ + 1  # velden leegmaken
                st.rerun()

    def _render_form(self) -> None:
        st.subheader("Nieuwe vraag")
        k = f"own-{st.session_state.get(FORM_KEY, 0)}-"
        names = self._controller.method_name
        methods = self._controller.method_ids()

        integrand = st.text_input("Functie onder het integraalteken (LaTeX)", key=k + "f",
                                  placeholder=r"bv. x^2 e^{x^3}   of   \frac{1}{x^2+4}")
        if integrand.strip():
            st.latex(rf"\int {integrand}\,dx")
        difficulty = st.slider("Niveau", 1, 5, 2, key=k + "level")
        best = st.selectbox("Beste methode", methods, format_func=names, key=k + "best")
        slower = st.multiselect("Werkt ook, maar trager (gedeeltelijke score)",
                                [m for m in methods if m != best], format_func=names, key=k + "slow")
        method_hint = st.text_input("Hint bij de methodekeuze (niet verplicht)", key=k + "mhint",
                                    placeholder="bv. Wat is de afgeleide van $x^3$?")
        primitive = st.text_input("Primitieve (LaTeX, leeg = enkel de methode vragen)", key=k + "F",
                                  placeholder=r"bv. \frac{1}{3}e^{x^3}")
        if primitive.strip():
            st.latex(rf"F(x) = {primitive} + C")
        primitive_hint = st.text_input("Hint bij de primitieve (niet verplicht)", key=k + "phint")
        author = st.text_input("Jouw naam", key="own-author", placeholder="bv. mevr. Van Genegen")

        draft = OwnQuestionDraft(integrand, difficulty, best, tuple(slower), method_hint,
                                 primitive, primitive_hint, author or "leraar")
        with st.container(horizontal=True):
            if st.button("Controleren", icon="🔍", key=k + "check", disabled=not integrand.strip()):
                if (error := self._controller.check_own_question(draft)) is None:
                    st.success("In orde: de app kan de integraal lezen"
                               + (" en de primitieve klopt." if primitive.strip() else "."))
                else:
                    st.error(error)
            if st.button("Toevoegen", type="primary", icon="➕", key=k + "add",
                         disabled=not integrand.strip()):
                if self._controller.handle_add_own_question(draft):
                    st.session_state[FORM_KEY] = st.session_state.get(FORM_KEY, 0) + 1
                st.rerun()
        st.caption("Bij het toevoegen wordt de primitieve nagekeken (afgeleide = integrand). "
                   "Leerlingen mogen elke vorm intypen die gelijk is op een constante na.")

    def _render_list(self) -> None:
        own = self._controller.own_questions()
        st.subheader(f"Eigen vragen ({len(own)})")
        if not own:
            st.caption("Nog geen eigen vragen.")
            return
        for question in own:
            with st.container(border=True):
                st.latex(question.integral.latex())
                methods = ", ".join(self._controller.method_name(m) for m in sorted(question.target_methods))
                st.caption(f"{question.id} · niveau {question.difficulty} · {methods} · "
                           f"{question.step_count()} stap(pen) · {question.author}")
                if st.button("Verwijderen", key=f"del-{question.id}", type="tertiary", icon="🗑️"):
                    self._controller.handle_delete_own_question(question.id)
                    st.rerun()

