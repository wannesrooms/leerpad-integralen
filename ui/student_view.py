"""View (MVC): tekent de leerlingpagina met Streamlit en geeft acties door aan de controller.

De View beslist niets zelf: ze toont de toestand van de sessie en roept bij een klik
een handle_...-methode van de controller op, gevolgd door st.rerun().
"""

from __future__ import annotations

import html

import streamlit as st

from model.engine import QuizSession
from model.questions import Evaluation, Verdict
from service import PRACTICE
from ui.length_picker import length_picker
from ui.step_renderer import StreamlitStepRenderer
from ui.student_controller import StudentController
from ui.theme import badges, hero

ICONS = {Verdict.CORRECT: "✅", Verdict.PARTIAL: "🟡", Verdict.WRONG: "❌"}
MODES = {False: "Methode + primitieve", True: "Enkel methode kiezen"}
HELP_URL = "/methoden"  # de hulppagina (ui/help_view.py); opent in een nieuw tabblad


class StudentView:
    def __init__(self, controller: StudentController) -> None:
        self._controller = controller

    def render(self) -> None:
        hero("Leerpad integralen", "Herken de juiste methode, en reken ze uit.")
        self._render_profile_sidebar()
        session = self._controller.session()
        if session is None:
            self._render_start()
        elif session.is_finished():
            self._render_summary(session)
        else:
            self._render_step(session)

    # ---------- zijbalk: het leerlingprofiel ----------
    def _render_profile_sidebar(self) -> None:
        profile = self._controller.profile()
        with st.sidebar:
            st.link_button("📘 Uitleg bij de methoden", HELP_URL, width="stretch")
            st.header("Jouw profiel")
            if profile is None:
                st.caption("Start een quiz om je profiel op te bouwen.")
                return
            st.metric("Niveau", f"{profile.level} / {profile.MAX_LEVEL}")
            streak = "🔥" * profile.good_streak or "–"
            st.caption(f"Oefeningen goed op rij: {streak} (bij {profile.LEVEL_UP_STREAK} ga je een "
                       f"niveau hoger, bij {profile.LEVEL_DOWN_STREAK} foute op rij een niveau lager)")
            st.subheader("Beheersing")
            for family in self._controller.families():
                value = profile.mastery(family)
                if value is None:
                    st.caption(f"{family.name}: nog niet geoefend")
                else:
                    st.progress(value, text=f"{family.name}: {value:.0%}")
            if review := profile.review_queue():
                names = ", ".join(self._controller.method_name(m) for m in review)
                st.info(f"Komt nog terug om te herhalen: {names}")

    # ---------- startscherm ----------
    def _render_start(self) -> None:
        profile = self._controller.profile()
        strategies = self._controller.strategies()
        left, right = st.columns([3, 2], gap="large")
        with left, st.container(key="kaart-start"):
            st.subheader("Start met oefenen")
            # Geen st.form: zo reageert het scherm meteen op de klascode (Enter of
            # wegklikken). Staat er een quiz klaar, dan beslist de leraar en verdwijnen
            # de eigen keuzes.
            name = st.text_input("Je naam", value=profile.student if profile else "", key="start-naam")
            code = st.text_input(
                "Klascode (niet verplicht)",
                placeholder="bv. 6WEA", key="start-code",
                help="Kreeg je een code van je leraar? Vul ze in, dan ziet je leraar je voortgang.",
            )
            quiz = self._controller.class_quiz(code)
            if quiz is None:
                methods_only = st.radio("Wat wil je oefenen?", options=list(MODES),
                                        format_func=MODES.get, horizontal=True, key="start-modus")
                length = length_picker(
                    "Aantal vragen", key="start-aantal", default=5,
                    help="Oneindig: je krijgt alle vragen, daarna komen ze in willekeurige "
                         "volgorde terug (nooit een vraag die je net nog had). Stoppen kan altijd.",
                )
                strategy = st.selectbox("Volgorde", options=list(strategies),
                                        format_func=strategies.get, key="start-volgorde")
            else:
                # de instellingen van de leraar (de service gebruikt ze sowieso)
                methods_only, length, strategy = quiz.methods_only, quiz.length, quiz.strategy
                self._render_quiz_card(quiz)
            closed = quiz is not None and not quiz.is_open
            if st.button("Start", type="primary", width="stretch", disabled=closed):
                self._controller.handle_start(name, strategy, length, methods_only, code)
                st.rerun()
            if error := self._controller.start_error():
                st.error(error)
        with right, st.container(key="kaart-uitleg"):
            st.markdown("**Hoe werkt het?**")
            st.markdown(
                "1. Je krijgt een integraal en kiest eerst **de methode**.\n"
                "2. Daarna geef je (meestal) **een primitieve**: typ, of gebruik de knoppen.\n"
                "3. Vast? Vraag een **hint** (kost een beetje score).\n"
                "4. De vragen passen zich aan **je niveau** aan."
            )
            st.link_button("📘 Uitleg bij alle methoden", HELP_URL, width="stretch",
                           help="Opent in een nieuw tabblad: per methode wanneer je ze gebruikt, met voorbeelden.")
            st.caption(f"{self._controller.question_count()} vragen in de vragenbank, "
                       f"waarvan {self._controller.question_count(True)} met een methodekeuze.")

    @staticmethod
    def _render_quiz_card(quiz) -> None:
        """Wat de leerling ziet als de leraar een quiz klaarzette voor deze klascode."""
        if not quiz.is_open:
            st.warning(f"De quiz voor klascode {quiz.code} is gesloten. Vraag het aan je leraar.")
            return
        aantal = "∞ oneindig" if quiz.length is None else f"{quiz.length} vragen"
        soort = MODES[quiz.methods_only].lower()
        st.info(f"**{quiz.title or 'Klasquiz ' + quiz.code}**  \n"
                f"Je leraar zette deze quiz klaar: {aantal}, {soort}. "
                "Aantal, volgorde en vragen liggen vast.", icon="🏫")

    # ---------- een vraag ----------
    def _render_step(self, session: QuizSession) -> None:
        question = session.current_question()
        step = session.current_step()
        profile = self._controller.profile()
        number = session.question_number()
        quiz = html.escape(self._controller.quiz_title() or "")  # tekst van de leraar
        level = f"Niveau {profile.level}" if profile else ""
        if session.is_endless():
            badges(*filter(None, [quiz, f"Vraag {number}", "∞ oneindig", level]))
        else:
            badges(*filter(None, [quiz, f"Vraag {number} van {session.length}", level]))
            st.progress((number - 1) / session.length)

        with st.container(key="kaart-vraag"):
            if question.is_multistep():
                st.caption(f"Stap {session.step_index() + 1} van {question.step_count()}")
            st.latex(question.integral.latex())
            st.markdown(f"**{step.prompt_latex}**")
            for hint_number, hint in enumerate(session.visible_hints(), start=1):
                st.info(f"Hint {hint_number}: {hint.text_latex}", icon="💡")

            key = f"{number}-{session.step_index()}"
            if session.is_answered():
                self._render_feedback(session.last_evaluation(), step)
                if st.button("Volgende", type="primary", key=f"next-{key}", icon="➡️"):
                    self._controller.handle_next()
                    st.rerun()
            else:
                value = step.accept(StreamlitStepRenderer(key_prefix=key))
                with st.container(horizontal=True, key=f"acties-{key}"):
                    if st.button("Controleer", type="primary", key=f"check-{key}", disabled=value is None):
                        self._controller.handle_answer(value)
                        st.rerun()
                    if st.button("Hint", key=f"hint-{key}", icon="💡",
                                 disabled=session.hints_used() >= step.hint_count()):
                        self._controller.handle_hint()
                        st.rerun()

        if st.button("Stoppen en resultaat bekijken", type="tertiary", key=f"stop-{key}"):
            self._controller.handle_finish()
            st.rerun()

    @staticmethod
    def _render_feedback(evaluation: Evaluation, step) -> None:
        text = f"{ICONS[evaluation.verdict]} Score {evaluation.score:.2f}. {evaluation.feedback}"
        if evaluation.verdict is Verdict.CORRECT:
            st.success(text)
            return
        # bij een fout of gedeeltelijk juist antwoord: altijd het juiste antwoord tonen
        text += f"  \n**Juist antwoord:** {step.solution_text()}"
        if evaluation.verdict is Verdict.PARTIAL:
            st.warning(text)
        else:
            st.error(text)

    # ---------- einde ----------
    def _render_summary(self, session: QuizSession) -> None:
        st.success(f"Klaar, {session.student}! Gemiddelde score: {session.average_score():.2f}")
        profile = self._controller.profile()
        attempts = session.attempts()
        cols = st.columns(3)
        cols[0].metric("Vragen", len({a.question_id for a in attempts}))
        cols[1].metric("Juist", sum(a.evaluation.verdict is Verdict.CORRECT for a in attempts),
                       help="aantal stappen helemaal juist")
        cols[2].metric("Niveau", f"{profile.level} / {profile.MAX_LEVEL}" if profile else "–")
        if profile is not None and (weak := profile.weakest_methods()):
            names = ", ".join(self._controller.method_name(m) for m in weak)
            st.warning(f"Oefen nog wat extra op: {names}")
        if session.quiz_code != PRACTICE:
            st.caption(f"Je resultaten zijn doorgegeven aan je leraar (klascode {session.quiz_code}).")

        with st.container(key="kaart-overzicht"):
            st.markdown("**Jouw antwoorden**")
            for attempt in attempts[-30:]:  # bij 'oneindig' enkel de laatste 30
                question = self._controller.question(attempt.question_id)
                integral = f"${question.integral.latex()}$" if question else f"`{attempt.question_id}`"
                st.markdown(f"{ICONS[attempt.evaluation.verdict]} {integral} · stap "
                            f"{attempt.step_index + 1} · score {attempt.evaluation.score:.2f}")
        if st.button("Nieuwe quiz (je profiel blijft bewaard)", type="primary"):
            self._controller.handle_stop()
            st.rerun()
