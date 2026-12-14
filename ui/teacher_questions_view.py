"""View (MVC) voor de leraar: eigen vragen toevoegen, bewerken en beheren.

Elke leraar ziet hier enkel de eigen vragen en kan enkel die bewerken of verwijderen.
De beheerder krijgt drie tabbladen: 'Controleren' (hetzelfde scherm als beheer.py, zie
ui/review_screen.py), vragen maken en bewerken (van iedereen) en het archief.
Eigen vragen komen in data/eigen_vragen.json (online: in de databank), niet in jouw
vragenbank. De rechten worden nagekeken in de QuizService, niet enkel hier.
"""

from __future__ import annotations

import streamlit as st

from model.questions import OwnQuestion, ReviewStatus
from service.own_questions import SLOWER_QUALITY, OwnQuestionDraft
from ui.review_screen import ReviewScreen
from ui.teacher_controller import TeacherController

FORM_KEY = "own_form_round"
IMPORT_KEY = "own_import_round"  # telt op na elke toevoeging: zo worden de velden leeg
ALL = "alle"


class OwnQuestionsView:
    def __init__(self, controller: TeacherController) -> None:
        self._controller = controller

    def render(self) -> None:
        if not self._controller.is_admin():
            self._render_form_and_list()
            return
        pending = len(self._controller.review_queue())
        archive = self._controller.archived_questions()
        review, make, archived = st.tabs([f"🛠 Controleren (⏳ {pending})", "✏️ Vragen maken en bewerken",
                                          f"🗄️ Archief ({len(archive)})"])
        with review:
            # hetzelfde scherm als beheer.py, maar op de eigen vragen van leraren
            ReviewScreen(self._controller.review_source(), key="own-review").render()
        with make:
            self._render_form_and_list()
        with archived:
            if not archive:
                st.caption("Het archief is leeg.")
            for question in archive:
                self._archive_card(question)

    def _render_form_and_list(self) -> None:
        left, right = st.columns([3, 2], gap="large")
        with left:
            self._render_form()
        with right:
            if self._controller.is_admin():
                st.subheader("Alle eigen vragen")
                self._render_filtered_list()
            else:
                self._render_list(self._controller.own_questions(), "Mijn vragen", "mine")
            self._render_backup()

    # ---------- formulier: nieuw of bewerken ----------
    def _render_form(self) -> None:
        editing = self._controller.editing()
        draft = self._controller.edit_draft() if editing else None
        if editing and draft is None:  # niet meer te bewerken (bv. net gearchiveerd)
            editing = None
        st.subheader(f"Vraag {editing} bewerken" if editing else "Nieuwe vraag")
        k = f"own-{st.session_state.get(FORM_KEY, 0)}-{editing or 'nieuw'}-"
        names = self._controller.method_name
        methods = self._controller.method_ids()
        start = draft or OwnQuestionDraft("", 2, ())

        integrand = st.text_input("Functie onder het integraalteken (LaTeX)", value=start.integrand,
                                  key=k + "f", placeholder=r"bv. x^2 e^{x^3}   of   \frac{1}{x^2+4}")
        if integrand.strip():
            st.latex(rf"\int {integrand}\,dx")
        difficulty = st.slider("Niveau", 1, 5, start.difficulty, key=k + "level")
        scores, feedback = self._render_scores(start, methods, k)
        method_hint = st.text_input("Hint bij de methodekeuze (niet verplicht)", value=start.method_hint,
                                    key=k + "mhint", placeholder="bv. Wat is de afgeleide van $x^3$?")
        primitive = st.text_input("Primitieve (LaTeX, leeg = enkel de methode vragen)",
                                  value=start.primitive, key=k + "F", placeholder=r"bv. \frac{1}{3}e^{x^3}")
        if primitive.strip():
            st.latex(rf"F(x) = {primitive} + C")
        primitive_hint = st.text_input("Hint bij de primitieve (niet verplicht)",
                                       value=start.primitive_hint, key=k + "phint")

        new = OwnQuestionDraft(integrand, difficulty, scores, feedback, method_hint,
                               primitive, primitive_hint, start.extra_targets)
        try:
            new.check_scores()
            ready = bool(integrand.strip())
        except ValueError as error:
            if scores:
                st.warning(str(error))
            ready = False
        with st.container(horizontal=True):
            if st.button("Controleren", icon="🔍", key=k + "check", disabled=not ready):
                if (error := self._controller.check_own_question(new)) is None:
                    st.success("In orde: de app kan de integraal lezen"
                               + (" en de primitieve klopt." if primitive.strip() else "."))
                else:
                    st.error(error)
            if editing:
                if st.button("Wijzigingen bewaren", type="primary", icon="💾", key=k + "save",
                             disabled=not ready):
                    if self._controller.handle_update_own_question(new):
                        self._next_round()
                    st.rerun()
                if st.button("Annuleren", key=k + "cancel"):
                    self._controller.handle_stop_editing()
                    self._next_round()
                    st.rerun()
            elif st.button("Toevoegen", type="primary", icon="➕", key=k + "add",
                           disabled=not ready):
                if self._controller.handle_add_own_question(new):
                    self._next_round()
                st.rerun()
        teacher = self._controller.teacher
        if self._controller.is_admin():
            note = "Als beheerder zijn je eigen vragen meteen goedgekeurd."
        else:
            note = ("Nieuwe en bewerkte vragen zijn 'te controleren' tot de beheerder ze nakijkt. "
                    "Ze doen intussen al mee in quizzen die niet op 'enkel goedgekeurde vragen' staan.")
        st.caption(f"Bewaard op naam van **{teacher.name}**. {note} Bij het bewaren wordt de "
                   "primitieve nagekeken (afgeleide = integrand); leerlingen mogen elke vorm "
                   "intypen die gelijk is op een constante na.")

    def _render_scores(self, start: OwnQuestionDraft, methods: list[str], k: str
                       ) -> tuple[tuple[tuple[str, float], ...], tuple[tuple[str, str], ...]]:
        """Welke methoden aanvaard worden, en hoeveel punten elk oplevert."""
        names = self._controller.method_name
        known = dict(start.scores)
        chosen = st.multiselect(
            "Aanvaarde methoden", methods, default=[m for m, _ in start.ordered_scores() if m in methods],
            format_func=names, key=k + "methods", placeholder="Kies de methode(n) die werken",
            help="Geef per methode een score. 100% = volle punten (meer methoden mag), "
                 "bv. 80% voor een methode die werkt maar trager is. Bij een lagere score "
                 "kun je feedback voor de leerling schrijven.")
        scores, feedback = [], []
        for number, method in enumerate(chosen):
            default = known.get(method, 1.0 if number == 0 else SLOWER_QUALITY)
            percent = st.slider(f"Score voor {names(method)}", 5, 100, int(round(default * 100)), step=5,
                                format="%d%%", key=k + "score-" + method)
            scores.append((method, percent / 100))
            if percent < 100:  # lagere score: wat zeg je tegen de leerling?
                text = st.text_input(f"Feedback als de leerling {names(method)} kiest", key=k + "fb-" + method,
                                     value=dict(start.feedback).get(method, SLOWER_FEEDBACK),
                                     help="De leerling ziet dit na het antwoord, gevolgd door "
                                          "'Sneller: ...' met de methode die 100% krijgt.")
                feedback.append((method, text))
        return tuple(scores), tuple(feedback)

    @staticmethod
    def _next_round() -> None:
        st.session_state[FORM_KEY] = st.session_state.get(FORM_KEY, 0) + 1

    # ---------- lijsten ----------
    def _render_filtered_list(self) -> None:
        questions = self._controller.own_questions()
        owners = {q.owner: self._controller.owner_name(q) for q in questions}
        statuses = {ALL: "alle statussen", **{s.value: f"{s.icon} {s.value}" for s in ReviewStatus}}
        with st.container(horizontal=True):
            status = st.selectbox("Status", list(statuses), format_func=statuses.get, key="own-f-status")
            owner = st.selectbox("Van", [ALL, *owners], key="own-f-owner",
                                 format_func=lambda o: "iedereen" if o == ALL else owners[o])
        chosen = [q for q in questions
                  if (status == ALL or q.status.value == status) and (owner == ALL or q.owner == owner)]
        self._render_list(chosen, None, "all")

    def _render_list(self, questions: tuple[OwnQuestion, ...] | list[OwnQuestion],
                     title: str | None, prefix: str) -> None:
        if title:
            st.subheader(f"{title} ({len(questions)})")
        if not questions:
            st.caption("Nog geen eigen vragen." if title else "Geen vragen met deze filters.")
            return
        for question in questions:
            self._card(question, prefix)

    def _card(self, own: OwnQuestion, prefix: str) -> None:
        question, key = own.question, f"{prefix}-{own.id}"
        with st.container(border=True):
            st.latex(question.integral.latex())
            methods = ", ".join(self._controller.method_name(m) for m in sorted(question.target_methods))
            st.caption(f"{own.status.icon} **{own.status.value}** · {own.id} · niveau "
                       f"{question.difficulty} · {methods} · {question.step_count()} stap(pen) · "
                       f"{self._controller.owner_name(own)}")
            if own.status is ReviewStatus.REJECTED and own.review_note:
                st.warning(f"Opmerking van de beheerder: {own.review_note}", icon="💬")
            with st.container(horizontal=True):
                if self._controller.can_edit_in_form(own.id) and st.button(
                        "Bewerken", key=f"edit-{key}", icon="✏️", type="tertiary"):
                    self._controller.handle_start_editing(own.id)
                    self._next_round()
                    st.rerun()
                if st.button("Verwijderen", key=f"del-{key}", type="tertiary", icon="🗑️"):
                    self._controller.handle_archive(own.id)
                    st.rerun()
                if self._controller.is_admin() and self._controller.teachers():
                    self._owner_picker(own, key)

    def _owner_picker(self, own: OwnQuestion, key: str) -> None:
        teachers = self._controller.teachers()
        with st.popover("Eigenaar", icon="👤"):
            names = {t.username: t.name for t in teachers}
            current = list(names).index(own.owner) if own.owner in names else 0
            chosen = st.selectbox("Hoort bij", list(names), index=current, format_func=names.get,
                                  key=f"owner-{key}")
            if st.button("Toewijzen", key=f"setowner-{key}", disabled=chosen == own.owner):
                self._controller.handle_set_owner(own.id, chosen)
                st.rerun()

    def _archive_card(self, own: OwnQuestion) -> None:
        with st.container(border=True):
            st.latex(own.question.integral.latex())
            st.caption(f"{own.status.icon} {own.status.value} · {own.id} · "
                       f"{self._controller.owner_name(own)}")
            with st.container(horizontal=True):
                if st.button("Terugzetten", key=f"restore-{own.id}", icon="↩️"):
                    self._controller.handle_restore(own.id)
                    st.rerun()
                with st.popover("Definitief wissen", icon="🗑️"):
                    st.caption("Kan niet ongedaan gemaakt worden. Resultaten van leerlingen "
                               "blijven, maar tonen deze integraal niet meer.")
                    if st.button("Ja, wissen", key=f"purge-{own.id}", type="primary"):
                        self._controller.handle_purge(own.id)
                        st.rerun()

    # ---------- bewaren en terugzetten ----------
    def _render_backup(self) -> None:
        """Eigen vragen als tekst bewaren, en later (of op een andere pc) terugzetten."""
        mine = self._controller.own_questions()
        whose = "alle eigen vragen" if self._controller.is_admin() else "je eigen vragen"
        with st.expander("💾 Eigen vragen bewaren of terugzetten"):
            st.caption(f"Download {whose} als tekstbestand, om mee te nemen naar een andere "
                       "computer of te delen met een collega.")
            text = self._controller.export_own_questions()
            st.download_button("Download als tekstbestand", text, file_name="eigen_vragen.txt",
                               mime="text/plain", icon="⬇️", disabled=not mine)
            if mine:
                st.code(text, language="json", height=160)  # rechtsboven staat een kopieerknop

            st.markdown("**Terugzetten**")
            if not self._controller.is_admin():
                st.caption("Teruggezette vragen staan op jouw naam en zijn eerst 'te controleren'.")
            round_ = st.session_state.get(IMPORT_KEY, 0)
            upload = st.file_uploader("Tekstbestand", type=["txt", "json"], key=f"imp-file-{round_}")
            pasted = st.text_area("... of plak de tekst hier", height=100, key=f"imp-text-{round_}")
            source = upload.getvalue().decode("utf-8") if upload is not None else pasted
            if st.button("Vragen toevoegen", icon="📥", key="imp-go", disabled=not source.strip()):
                self._controller.handle_import_own_questions(source)
                st.session_state[IMPORT_KEY] = round_ + 1  # velden leegmaken
                st.rerun()
