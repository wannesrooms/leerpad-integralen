"""View (MVC) voor de leraar: de quiz voor de gekozen klascode instellen.

Geen st.form: zo past de voorvertoning (hoeveel vragen, welke niveaus) zich
meteen aan terwijl de leraar filters verandert. Bewaren gebeurt pas met de knop.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from model.quiz import Quiz
from ui.length_picker import length_picker
from ui.teacher_controller import TeacherController

MODES = {False: "Methode + primitieve", True: "Enkel methode kiezen"}


class QuizSettingsView:
    def __init__(self, controller: TeacherController) -> None:
        self._controller = controller

    def render(self) -> None:
        saved = self._controller.quiz()
        quiz = self._controller.quiz_or_new()
        code = quiz.code
        k = f"quiz-{code}-"  # widgetsleutels per klascode
        if saved is None:
            st.info(f"Er staat nog geen quiz klaar voor **{code}**: leerlingen met deze code "
                    "oefenen nu vrij (ze kiezen zelf aantal en volgorde, uit alle vragen).")
        else:
            state = "🟢 open" if saved.is_open else "🔴 gesloten"
            st.success(f"Quiz **{saved.title or code}** staat klaar ({state}). Leerlingen die "
                       f"**{code}** invullen, krijgen deze vragen; hun eigen keuzes op het "
                       "startscherm tellen dan niet.")

        if saved is not None and self._controller.is_admin():
            self._render_owner(saved, k)
        self._render_copy(code, k)
        left, right = st.columns([3, 2], gap="large")
        with left:
            st.subheader("Algemeen")
            title = st.text_input("Titel (zien de leerlingen)", value=quiz.title, key=k + "title",
                                  placeholder="bv. Herhaling substitutie")
            is_open = st.toggle("Open voor leerlingen", value=quiz.is_open, key=k + "open")
            methods_only = st.radio("Wat oefenen?", list(MODES), format_func=MODES.get,
                                    index=int(quiz.methods_only), horizontal=True, key=k + "mode")
            length = length_picker("Aantal vragen", key=k + "length", default=quiz.length)
            strategies = self._controller.strategies()
            strategy = st.selectbox("Volgorde", list(strategies), format_func=strategies.get,
                                    index=list(strategies).index(quiz.strategy)
                                    if quiz.strategy in strategies else 0, key=k + "strategy")

            st.subheader("Welke vragen?")
            levels = st.slider("Niveau", 1, 5, (quiz.min_level, quiz.max_level), key=k + "levels")
            seen = self._seen_methods(quiz, k)
            names = self._controller.method_name
            focus = st.multiselect(
                "Focus op (niet verplicht)", self._controller.method_ids(),
                default=[m for m in quiz.focus_methods if m in self._controller.method_ids()],
                format_func=names, key=k + "focus",
                help="Enkel vragen die minstens één van deze methoden oefenen. Leeg = geen focus.")
            approved_only = st.checkbox("Enkel goedgekeurde vragen", value=quiz.approved_only,
                                        key=k + "approved",
                                        help="Aan: enkel vragen die de beheerder goedkeurde. Uit: ook eigen vragen van "
                                             "leraren die nog te controleren zijn (afgewezen vragen "
                                             "komen nooit in een quiz).")

        draft = Quiz(code, title.strip(), is_open, methods_only, length, strategy,
                     seen, tuple(focus), levels[0], levels[1], approved_only, quiz.excluded)
        with right:
            excluded = self._preview(draft, k)
        draft = draft.with_changes(excluded=excluded)

        with st.container(horizontal=True):
            if st.button("Quiz bewaren", type="primary", icon="💾", key=k + "save"):
                self._controller.handle_save_quiz(draft)
                st.rerun()
            if saved is not None and st.button("Quiz verwijderen", icon="🗑️", key=k + "delete"):
                self._controller.handle_delete_quiz()
                for name in [n for n in st.session_state if str(n).startswith(k)]:
                    del st.session_state[name]
                st.rerun()

    def _render_owner(self, saved: Quiz, k: str) -> None:
        """Enkel de beheerder: van wie is deze quiz? (oude quizzen hebben nog geen eigenaar)"""
        teachers = self._controller.teachers()
        st.caption(f"Eigenaar: **{self._controller.name_of(saved.owner)}**")
        if not teachers:
            return
        with st.popover("Eigenaar wijzigen", icon="👤"):
            names = {t.username: t.name for t in teachers}
            chosen = st.selectbox("Hoort bij", list(names), format_func=names.get, key=k + "owner",
                                  index=list(names).index(saved.owner) if saved.owner in names else 0)
            if st.button("Toewijzen", key=k + "setowner", disabled=chosen == saved.owner):
                self._controller.handle_set_quiz_owner(chosen)
                st.rerun()

    def _render_copy(self, code: str, k: str) -> None:
        others = self._controller.other_quizzes()
        if not others:
            return
        with st.expander("Instellingen overnemen van een andere klas"):
            labels = {q.code: f"{q.code}" + (f" · {q.title}" if q.title else "") for q in others}
            source = st.selectbox("Klas", list(labels), format_func=labels.get, key=k + "copyfrom")
            st.caption(f"Overschrijft de quiz van {code}. Je kunt daarna nog aanpassen.")
            if st.button("Overnemen", key=k + "copy", icon="📋"):
                if self._controller.handle_copy_quiz(source):
                    # widgets van deze klas opnieuw laten beginnen bij de nieuwe instellingen
                    for name in [n for n in st.session_state if str(n).startswith(k)]:
                        del st.session_state[name]
                st.rerun()

    # ---------- geziene methoden ----------
    def _seen_methods(self, quiz: Quiz, k: str) -> tuple[str, ...] | None:
        all_seen = st.toggle("Alle methoden zijn al gezien", value=quiz.seen_methods is None,
                             key=k + "allseen")
        if all_seen:
            return None
        seen = set(quiz.seen_methods or ())
        result: list[str] = []
        st.caption("Vink per familie aan wat al in de les aan bod kwam. Een vraag doet mee "
                   "als AL haar methoden gezien zijn.")
        for family in self._controller.families():
            with st.expander(family.name, expanded=False):
                whole = st.checkbox("Hele familie gezien", value=family.id in seen,
                                    key=k + "fam-" + family.id)
                if whole:
                    result.append(family.id)
                    continue
                options = [m.id for m in family.leaves()]
                chosen = st.multiselect("Geziene methoden", options,
                                        default=[m for m in options if m in seen],
                                        format_func=self._controller.method_name,
                                        key=k + "met-" + family.id, label_visibility="collapsed")
                result.extend(chosen)
        return tuple(result)

    # ---------- voorvertoning ----------
    def _preview(self, draft: Quiz, k: str) -> tuple[str, ...]:
        """Toont de vragen die de filters doorlaten; geeft de weggevinkte id's terug."""
        st.subheader("Voorvertoning")
        candidates = self._controller.pool(draft, include_excluded=True)
        if not candidates:
            st.warning("Geen enkele vraag voldoet aan deze filters.")
            return draft.excluded
        counts = self._controller.level_counts(candidates)
        st.bar_chart(pd.DataFrame({"Niveau": [str(n) for n in counts], "Vragen": list(counts.values())}),
                     x="Niveau", y="Vragen", height=170)

        table = pd.DataFrame.from_records([{
            "Gebruiken": q.id not in draft.excluded,
            "Integraal": q.integral.latex(),
            "Niveau": q.difficulty,
            "Methoden": ", ".join(self._controller.method_name(m) for m in sorted(q.target_methods)),
            "✅": q.approved,
            "Id": q.id,
        } for q in candidates])
        # de sleutel hangt af van de filters: andere filters = verse tabel
        signature = hash(tuple(q.id for q in candidates)) & 0xFFFFFF
        edited = st.data_editor(
            table, hide_index=True, width="stretch", height=320, key=f"{k}table-{signature}",
            disabled=["Integraal", "Niveau", "Methoden", "✅", "Id"],
            column_config={"Gebruiken": st.column_config.CheckboxColumn(width="small"),
                           "✅": st.column_config.CheckboxColumn(help="goedgekeurd", width="small")})
        excluded = tuple(edited.loc[~edited["Gebruiken"], "Id"])
        st.metric("Vragen in deze quiz", len(candidates) - len(excluded),
                  help="Vink 'Gebruiken' uit om een vraag met de hand weg te laten.")
        if draft.length is not None and len(candidates) - len(excluded) < draft.length:
            st.caption("Minder vragen dan het gekozen aantal: de quiz wordt korter.")

        self._show_one(candidates, k)
        return excluded

    def _show_one(self, candidates, k: str) -> None:
        with st.expander("Een vraag bekijken zoals de leerling ze krijgt"):
            ids = [q.id for q in candidates]
            question = self._controller.question(st.selectbox("Vraag", ids, key=k + "show"))
            if question is None:
                return
            st.latex(question.integral.latex())
            for number, step in enumerate(question.steps(), start=1):
                st.markdown(f"**Stap {number}.** {step.prompt_latex}")
                for n in range(step.hint_count()):
                    st.caption(f"💡 {step.hint(n).text_latex}")
