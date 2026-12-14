"""View (MVC) voor de leraar: eigen vragen toevoegen, bewerken en beheren.

Elke leraar ziet hier enkel de eigen vragen en kan enkel die bewerken of verwijderen.
De beheerder krijgt drie lijsten: 'Te controleren' (goedkeuren of afwijzen), alle eigen
vragen (van iedereen) en het archief (verwijderde vragen terugzetten of definitief wissen).
Eigen vragen komen in data/eigen_vragen.json (online: in de databank), niet in jouw
vragenbank. De rechten worden nagekeken in de QuizService, niet enkel hier.
"""

from __future__ import annotations

import streamlit as st

from model.questions import OwnQuestion, ReviewStatus
from service.own_questions import OwnQuestionDraft
from ui.teacher_controller import TeacherController

FORM_KEY = "own_form_round"
IMPORT_KEY = "own_import_round"  # telt op na elke toevoeging: zo worden de velden leeg
ALL = "alle"


class OwnQuestionsView:
    def __init__(self, controller: TeacherController) -> None:
        self._controller = controller

    def render(self) -> None:
        left, right = st.columns([3, 2], gap="large")
        with left:
            self._render_form()
        with right:
            if self._controller.is_admin():
                self._render_admin_lists()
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
        start = draft or OwnQuestionDraft("", 2, methods[0])

        integrand = st.text_input("Functie onder het integraalteken (LaTeX)", value=start.integrand,
                                  key=k + "f", placeholder=r"bv. x^2 e^{x^3}   of   \frac{1}{x^2+4}")
        if integrand.strip():
            st.latex(rf"\int {integrand}\,dx")
        difficulty = st.slider("Niveau", 1, 5, start.difficulty, key=k + "level")
        best = st.selectbox("Beste methode", methods, format_func=names, key=k + "best",
                            index=methods.index(start.best_method) if start.best_method in methods else 0)
        slower = st.multiselect("Werkt ook, maar trager (gedeeltelijke score)",
                                [m for m in methods if m != best], format_func=names, key=k + "slow",
                                default=[m for m in start.slower_methods if m in methods and m != best])
        method_hint = st.text_input("Hint bij de methodekeuze (niet verplicht)", value=start.method_hint,
                                    key=k + "mhint", placeholder="bv. Wat is de afgeleide van $x^3$?")
        primitive = st.text_input("Primitieve (LaTeX, leeg = enkel de methode vragen)",
                                  value=start.primitive, key=k + "F", placeholder=r"bv. \frac{1}{3}e^{x^3}")
        if primitive.strip():
            st.latex(rf"F(x) = {primitive} + C")
        primitive_hint = st.text_input("Hint bij de primitieve (niet verplicht)",
                                       value=start.primitive_hint, key=k + "phint")

        new = OwnQuestionDraft(integrand, difficulty, best, tuple(slower), method_hint,
                               primitive, primitive_hint, start.extra_targets)
        with st.container(horizontal=True):
            if st.button("Controleren", icon="🔍", key=k + "check", disabled=not integrand.strip()):
                if (error := self._controller.check_own_question(new)) is None:
                    st.success("In orde: de app kan de integraal lezen"
                               + (" en de primitieve klopt." if primitive.strip() else "."))
                else:
                    st.error(error)
            if editing:
                if st.button("Wijzigingen bewaren", type="primary", icon="💾", key=k + "save",
                             disabled=not integrand.strip()):
                    if self._controller.handle_update_own_question(new):
                        self._next_round()
                    st.rerun()
                if st.button("Annuleren", key=k + "cancel"):
                    self._controller.handle_stop_editing()
                    self._next_round()
                    st.rerun()
            elif st.button("Toevoegen", type="primary", icon="➕", key=k + "add",
                           disabled=not integrand.strip()):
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

    @staticmethod
    def _next_round() -> None:
        st.session_state[FORM_KEY] = st.session_state.get(FORM_KEY, 0) + 1

    # ---------- lijsten ----------
    def _render_admin_lists(self) -> None:
        queue = self._controller.review_queue()
        archive = self._controller.archived_questions()
        review, everything, archived = st.tabs([f"⏳ Te controleren ({len(queue)})",
                                                "📚 Alle eigen vragen", f"🗄️ Archief ({len(archive)})"])
        with review:
            if not queue:
                st.caption("Niets te controleren. 🎉")
            for question in queue:
                self._card(question, "rev", review_buttons=True)
        with everything:
            self._render_filtered_list()
        with archived:
            if not archive:
                st.caption("Het archief is leeg.")
            for question in archive:
                self._archive_card(question)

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

    def _card(self, own: OwnQuestion, prefix: str, review_buttons: bool = False) -> None:
        question, key = own.question, f"{prefix}-{own.id}"
        with st.container(border=True):
            st.latex(question.integral.latex())
            methods = ", ".join(self._controller.method_name(m) for m in sorted(question.target_methods))
            st.caption(f"{own.status.icon} **{own.status.value}** · {own.id} · niveau "
                       f"{question.difficulty} · {methods} · {question.step_count()} stap(pen) · "
                       f"{self._controller.owner_name(own)}")
            if own.status is ReviewStatus.REJECTED and own.review_note:
                st.warning(f"Opmerking van de beheerder: {own.review_note}", icon="💬")
            if review_buttons:
                self._details(own)
            with st.container(horizontal=True):
                if review_buttons:
                    if st.button("Goedkeuren", key=f"ok-{key}", icon="✅", type="primary"):
                        self._controller.handle_approve(own.id)
                        st.rerun()
                    with st.popover("Afwijzen", icon="❌"):
                        note = st.text_area("Waarom? (ziet de leraar)", key=f"note-{key}")
                        if st.button("Afwijzen", key=f"no-{key}"):
                            self._controller.handle_reject(own.id, note)
                            st.rerun()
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

    def _details(self, own: OwnQuestion) -> None:
        """Wat de leerling krijgt, zodat de beheerder kan beoordelen zonder te bewerken."""
        with st.expander("Details"):
            for number, step in enumerate(own.question.steps(), start=1):
                st.markdown(f"**Stap {number}:** {step.prompt_latex}")
                for line in self._step_lines(step):
                    st.markdown(f"- {line}")

    def _step_lines(self, step) -> list[str]:
        lines = []
        for accepted in getattr(step, "accepted", ()):  # methodestap
            lines.append(f"{self._controller.method_name(accepted.method_id)} "
                         f"(score {accepted.quality:.0%})")
        if (expected := getattr(step, "expected", None)) is not None:  # primitieve
            lines.append(f"verwacht: ${expected.latex()}$")
        for n in range(step.hint_count()):
            lines.append(f"💡 hint: {step.hint(n).text_latex}")
        return lines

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
