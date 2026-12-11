"""Het verloop van één leerling in één quiz (Observer: dit is het 'observed' object)."""

from __future__ import annotations

from collections.abc import Sequence

from model.engine.strategies import SelectionStrategy
from model.learner import Attempt, AttemptObserver
from model.questions import Evaluation, Hint, Question, Response, Step


class QuizSession:
    """Houdt bij welke vraag en stap aan de beurt is, beoordeelt antwoorden
    en verwittigt observers na elke beoordeelde stap.

    Verloop van één stap:
        current_step() -> (request_hint())* -> submit(value) -> advance()
    Tussen submit() en advance() is de stap 'beantwoord' en kan de View de
    feedback tonen (last_evaluation()).

    Invarianten:
    - is_finished() is waar als er geen huidige vraag meer is;
    - er worden nooit meer dan `length` vragen gesteld, en nooit twee keer dezelfde;
    - length None = oneindig: de sessie stopt pas als de leerling stopt. Of een vraag
      dan terugkomt, beslist de strategie (zie EndlessStrategy).
    """

    def __init__(
            self,
            student: str,
            pool: Sequence[Question],
            strategy: SelectionStrategy,
            length: int | None,
            quiz_code: str = "oefenen",
    ) -> None:
        if length is not None and length < 1:
            raise ValueError("Een quiz heeft minstens één vraag.")
        if not pool:
            raise ValueError("Er zijn geen vragen om uit te kiezen.")
        self._student = student
        self._pool = tuple(pool)
        self._strategy = strategy  # aggregatie: verwisselbaar (Strategy-patroon)
        self._length = None if length is None else min(length, len(self._pool))
        self._quiz_code = quiz_code
        self._observers: list[AttemptObserver] = []
        self._asked: list[str] = []
        self._attempts: list[Attempt] = []
        self._current: Question | None = None
        self._step_index = 0
        self._hints_used = 0
        self._last_evaluation: Evaluation | None = None
        self._next_question()

    # ---------- observers ----------
    def add_observer(self, observer: AttemptObserver) -> None:
        self._observers.append(observer)

    def _notify(self, attempt: Attempt) -> None:
        for observer in self._observers:
            observer.on_attempt(attempt)

    # ---------- toestand opvragen ----------
    @property
    def student(self) -> str:
        return self._student

    @property
    def quiz_code(self) -> str:
        return self._quiz_code

    @property
    def length(self) -> int | None:
        """Aantal vragen, of None bij een oneindige sessie."""
        return self._length

    def is_endless(self) -> bool:
        return self._length is None

    def is_finished(self) -> bool:
        return self._current is None

    def current_question(self) -> Question | None:
        return self._current

    def current_step(self) -> Step | None:
        return None if self._current is None else self._current.steps()[self._step_index]

    def question_number(self) -> int:
        """Hoeveelste vraag dit is (vanaf 1)."""
        return len(self._asked)

    def step_index(self) -> int:
        return self._step_index

    def hints_used(self) -> int:
        return self._hints_used

    def visible_hints(self) -> list[Hint]:
        step = self.current_step()
        return [] if step is None else [step.hint(n) for n in range(self._hints_used)]

    def is_answered(self) -> bool:
        """Is de huidige stap al beoordeeld (en wacht ze op advance())?"""
        return self._last_evaluation is not None

    def last_evaluation(self) -> Evaluation | None:
        return self._last_evaluation

    def attempts(self) -> tuple[Attempt, ...]:
        return tuple(self._attempts)

    def average_score(self) -> float:
        if not self._attempts:
            return 0.0
        return sum(a.evaluation.score for a in self._attempts) / len(self._attempts)

    # ---------- acties ----------
    def request_hint(self) -> Hint | None:
        """Geeft de volgende hint vrij, of None als er geen meer zijn."""
        self._require_open_step()
        hint = self.current_step().hint(self._hints_used)
        if hint is not None:
            self._hints_used += 1
        return hint

    def submit(self, value: str | int) -> Evaluation:
        """Beoordeelt het antwoord op de huidige stap en verwittigt de observers."""
        self._require_open_step()
        response = Response(value, self._hints_used)
        evaluation = self.current_step().grade(response)
        self._last_evaluation = evaluation
        attempt = Attempt(
            quiz_code=self._quiz_code,
            student=self._student,
            question_id=self._current.id,
            step_index=self._step_index,
            response=response,
            evaluation=evaluation,
            methods=self._current.target_methods,
            difficulty=self._current.difficulty,
            step_count=self._current.step_count(),
        )
        self._attempts.append(attempt)
        self._notify(attempt)
        return evaluation

    def advance(self) -> bool:
        """Naar de volgende stap of vraag. Geeft False als de quiz gedaan is."""
        if self.is_finished():
            return False
        if not self.is_answered():
            raise RuntimeError("Beantwoord eerst de huidige stap.")
        self._last_evaluation = None
        self._hints_used = 0
        if self._step_index + 1 < self._current.step_count():
            self._step_index += 1
        else:
            self._next_question()
        return not self.is_finished()

    def stop(self) -> None:
        """De leerling stopt zelf (nodig bij een oneindige sessie). Daarna is_finished()."""
        self._current = None
        self._last_evaluation = None
        self._step_index = 0

    # ---------- privé ----------
    def _next_question(self) -> None:
        self._step_index = 0
        self._current = None
        if self._length is not None and len(self._asked) >= self._length:
            return
        question = self._strategy.next_question(self._pool, self._asked)
        if question is not None:
            self._current = question
            self._asked.append(question.id)

    def _require_open_step(self) -> None:
        """Preconditie van request_hint() en submit(): er is een onbeantwoorde stap."""
        if self.is_finished():
            raise RuntimeError("De quiz is afgelopen.")
        if self.is_answered():
            raise RuntimeError("Deze stap is al beantwoord; ga eerst verder.")
