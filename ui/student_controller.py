"""Controller (MVC): vertaalt wat de leerling doet naar oproepen op de facade.

Bewaart de QuizSession en het StudentProfile in de sessietoestand van Streamlit,
omdat Streamlit bij elke klik het hele script opnieuw uitvoert. De toestand wordt
meegegeven (dependency injection): in de app is dat st.session_state, in tests een dict.
"""

from __future__ import annotations

from collections.abc import MutableMapping
from typing import Any

from model.engine import QuizSession
from model.learner import StudentProfile
from model.methods import MethodNode
from model.questions import Evaluation, Question
from service import PRACTICE, QuizService


class StudentController:
    SESSION_KEY = "quiz_session"
    PROFILE_KEY = "student_profile"
    ERROR_KEY = "start_error"

    def __init__(self, service: QuizService, state: MutableMapping[str, Any]) -> None:
        self._service = service
        self._state = state

    # ---------- wat de View mag opvragen ----------
    def session(self) -> QuizSession | None:
        return self._state.get(self.SESSION_KEY)

    def profile(self) -> StudentProfile | None:
        return self._state.get(self.PROFILE_KEY)

    def strategies(self) -> dict[str, str]:
        return self._service.strategies()

    def question_count(self, methods_only: bool = False) -> int:
        return self._service.question_count(methods_only)

    def question(self, question_id: str) -> Question | None:
        return self._service.question(question_id)

    def families(self) -> tuple[MethodNode, ...]:
        return self._service.catalog().families()

    def method_name(self, method_id: str) -> str:
        return self._service.catalog().get(method_id).name

    def class_quiz(self, class_code: str):
        """De quiz die de leraar klaarzette voor deze klascode, of None (vrij oefenen)."""
        if not class_code.strip():
            return None
        return self._service.quiz(class_code)

    def quiz_title(self) -> str | None:
        """Titel van de klasquiz die de leraar klaarzette, of None bij vrij oefenen."""
        session = self.session()
        if session is None or session.quiz_code == PRACTICE:
            return None
        quiz = self._service.quiz(session.quiz_code)
        return None if quiz is None else (quiz.title or f"Klasquiz {quiz.code}")

    def start_error(self) -> str | None:
        return self._state.get(self.ERROR_KEY)

    # ---------- acties van de leerling ----------
    def handle_start(self, name: str, strategy: str, length: int | None,
                     methods_only: bool = False, class_code: str = "") -> None:
        """Start een quiz. Dezelfde naam opnieuw = verder met hetzelfde profiel.

        length None = oneindig; class_code leeg = oefenen zonder dat de leraar meekijkt.
        """
        try:
            profile = self.profile()
            if profile is None or profile.student != name.strip():
                profile = self._service.new_profile(name)
            self._state[self.SESSION_KEY] = self._service.start_practice(
                profile, strategy, length, methods_only, class_code)
            self._state[self.PROFILE_KEY] = profile
            self._state.pop(self.ERROR_KEY, None)
        except ValueError as error:
            self._state[self.ERROR_KEY] = str(error)

    def handle_hint(self) -> None:
        self._require_session().request_hint()

    def handle_answer(self, value: str | int) -> Evaluation:
        return self._require_session().submit(value)

    def handle_next(self) -> None:
        self._require_session().advance()

    def handle_finish(self) -> None:
        """De leerling stopt zelf: naar het overzicht van deze quiz."""
        self._require_session().stop()

    def handle_stop(self) -> None:
        """Stopt de quiz; het profiel blijft bewaard voor een volgende quiz."""
        self._state.pop(self.SESSION_KEY, None)

    def _require_session(self) -> QuizSession:
        session = self.session()
        if session is None:
            raise RuntimeError("Er loopt geen quiz.")
        return session
