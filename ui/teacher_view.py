"""View (MVC) voor de leraar: drie tabbladen per klascode.

- Live overzicht: ververst zichzelf elke REFRESH seconden (st.fragment met run_every),
  zonder dat de rest van de pagina opnieuw getekend wordt.
- Quiz instellen: zie ui/teacher_quiz_view.py.
- Eigen vragen: zie ui/teacher_questions_view.py.
- Leraren (enkel de beheerder): zie ui/teacher_accounts_view.py.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from model.classroom import Status, StudentProgress
from ui.teacher_controller import TeacherController
from ui.teacher_questions_view import OwnQuestionsView
from ui.teacher_accounts_view import TeachersView
from ui.teacher_quiz_view import QuizSettingsView
from ui.theme import hero

REFRESH = 5  # seconden
STATUS_ICON = {Status.ACTIVE: "🟢", Status.IDLE: "🟡", Status.AWAY: "⚪"}


def short(family_name: str) -> str:
    """'Rationale functies T(x)/N(x)' wordt 'Rationale functies': smallere kolommen."""
    return family_name.split(" (")[0].split(" T(")[0]


class TeacherView:
    def __init__(self, controller: TeacherController) -> None:
        self._controller = controller

    def render(self) -> None:
        hero("Lerarenscherm", "Zet een quiz klaar, voeg eigen vragen toe en volg je klas live.")
        self._render_class_picker()
        self._render_message()
        code = self._controller.selected_class()
        pending = len(self._controller.review_queue())  # enkel de beheerder heeft een wachtrij
        own_label = "➕ Eigen vragen" + (f" (⏳ {pending})" if pending else "")
        labels = ["📊 Live overzicht", "⚙️ Quiz instellen", own_label]
        if self._controller.is_admin():
            labels.append("👥 Leraren")
        tabs = st.tabs(labels)
        live, settings, own = tabs[:3]
        with own:
            OwnQuestionsView(self._controller).render()
        if len(tabs) > 3:
            with tabs[3]:
                TeachersView(self._controller).render()
        if code is None:
            for tab in (live, settings):
                tab.info("Kies links een klascode. Leerlingen vullen dezelfde code in op hun "
                         "startscherm; zodra iemand start, verschijnt die hier.")
            return
        if not self._controller.can_manage_class():
            for tab in (live, settings):
                tab.warning(f"Klascode **{code}** is in gebruik door "
                            f"{self._controller.class_owner_name()}. Kies links een andere klascode.",
                            icon="🔒")
            return
        with settings:
            QuizSettingsView(self._controller).render()
        with live:
            self._render_live()
            self._render_clear()

    def _render_message(self) -> None:
        """Als toast (rechtsonder): verschuift de pagina niet, zodat het gekozen tabblad blijft."""
        if (message := self._controller.pop_message()) is not None:
            kind, text = message
            st.toast(text, icon={"success": "✅", "error": "⚠️"}.get(kind, "ℹ️"), duration="long")

    # ---------- klas kiezen ----------
    def _render_class_picker(self) -> None:
        with st.sidebar:
            st.header("Klas")
            known = self._controller.class_codes()
            current = self._controller.selected_class()
            new = st.text_input("Klascode", value=current or "", placeholder="bv. 6WEA",
                                help="Geef deze code aan je leerlingen.")
            if known:
                st.caption("Eerder gebruikt: " + ", ".join(known[:8]))
            if new.strip().upper() != (current or ""):
                self._controller.handle_select(new)
                st.rerun()

    # ---------- het overzicht (ververst vanzelf) ----------
    @st.fragment(run_every=REFRESH)
    def _render_live(self) -> None:
        rows = self._controller.overview()
        code = self._controller.selected_class()
        quiz = self._controller.quiz()
        about = (f"quiz **{quiz.title or code}**" + ("" if quiz.is_open else " (gesloten)")
                 if quiz else "vrij oefenen (geen quiz ingesteld)")
        st.caption(f"Klascode **{code}** · {about} · ververst elke {REFRESH} s")
        if not rows:
            st.info(f"Nog niemand gestart met klascode {code}.")
            return

        active = [r for r in rows if r.status is Status.ACTIVE]
        helpers = [r for r in rows if r.needs_help]
        scores = [r.recent_score for r in rows if r.recent_score is not None]
        cols = st.columns(4)
        cols[0].metric("Leerlingen", len(rows))
        cols[1].metric("Nu bezig", len(active))
        cols[2].metric("Hulp nodig", len(helpers))
        cols[3].metric("Gem. score", f"{sum(scores) / len(scores):.0%}" if scores else "–")

        for row in helpers:
            latex = self._controller.integral_latex(row.last_question_id)
            where = f" bij ${latex}$" if latex else ""
            st.error(f"**{row.student}** had de laatste stappen fout{where}.", icon="🙋")

        st.dataframe(self._table(rows), hide_index=True, width="stretch",
                     column_config=self._columns())
        self._render_class_weaknesses(rows)

    def _table(self, rows: list[StudentProgress]) -> pd.DataFrame:
        families = self._controller.family_names()
        records = []
        for r in rows:
            record = {
                "": STATUS_ICON[r.status] + (" 🙋" if r.needs_help else ""),
                "Leerling": r.student,
                "Niveau": r.level,
                "Stappen": r.steps_answered,
                "Score (laatste 10)": r.recent_score,
                "Laatst actief": r.last_active.strftime("%H:%M"),
                "Oefent nog op": ", ".join(r.weak_methods),
            }
            record.update({short(name): r.family_mastery.get(name) for name in families})
            records.append(record)
        return pd.DataFrame.from_records(records)

    def _columns(self) -> dict:
        progress = {short(name): st.column_config.ProgressColumn(
                        short(name), help=name, min_value=0, max_value=1, format="percent")
                    for name in self._controller.family_names()}
        return {
            "": st.column_config.TextColumn(width="small"),
            "Niveau": st.column_config.NumberColumn(format="%d / 5"),
            "Score (laatste 10)": st.column_config.ProgressColumn(min_value=0, max_value=1, format="percent"),
            **progress,
        }

    def _render_class_weaknesses(self, rows: list[StudentProgress]) -> None:
        """Welke methoden voor de hele klas nog moeilijk zijn: input voor klassikale uitleg."""
        counts: dict[str, int] = {}
        for row in rows:
            for name in row.weak_methods:
                counts[name] = counts.get(name, 0) + 1
        if counts:
            top = sorted(counts.items(), key=lambda item: -item[1])[:5]
            st.markdown("**Moeilijk voor de klas:** " +
                        " · ".join(f"{name} ({n} lln.)" for name, n in top))

    # ---------- na de les ----------
    def _render_clear(self) -> None:
        with st.expander("Na de les: resultaten van deze klas wissen"):
            sure = st.checkbox("Ja, wis alle resultaten van deze klascode", key="clear-sure")
            if st.button("Wissen", disabled=not sure):
                self._controller.handle_clear()
                st.rerun()
