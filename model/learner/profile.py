"""Het leerlingprofiel: onthoudt hoe een leerling het doet (Observer van QuizSession)."""

from __future__ import annotations

from collections import Counter, deque

from model.learner.attempt import Attempt
from model.learner.observer import AttemptObserver
from model.methods import MethodNode
from model.questions import Mistake, MistakeKind


class StudentProfile(AttemptObserver):
    """Past zich aan na elke beoordeelde stap.

    Niveau (stap 6b): telt per AFGERONDE oefening, niet per stap.
    De score van een oefening is het gemiddelde van haar stappen.
    - oefening >= GOOD op je niveau (of hoger): reeks +1; na LEVEL_UP_STREAK op rij
      ga je één niveau omhoog. Een opfrisser (lager niveau) telt niet voor promotie;
    - oefening <  BAD (op eender welk niveau): na LEVEL_DOWN_STREAK op rij ga je één
      niveau omlaag. Je kunt dus altijd terugzakken;
    - daartussen (gedeeltelijk juist): het niveau blijft.
    Per stap:
    - beheersing per methode = voortschrijdend gemiddelde van de scores;
    - dezelfde fout REVIEW_AFTER keer, of een tragere methode gekozen:
      de methode komt in de herhalingswachtrij.

    Invariant: MIN_LEVEL <= level <= MAX_LEVEL.
    """

    GOOD = 0.9
    BAD = 0.5
    LEVEL_UP_STREAK = 3
    LEVEL_DOWN_STREAK = 2
    MASTERY_WEIGHT = 0.3  # gewicht van de nieuwste score
    REVIEW_AFTER = 2
    MIN_LEVEL, MAX_LEVEL = 1, 5

    def __init__(self, student: str, start_level: int = 1) -> None:
        if not self.MIN_LEVEL <= start_level <= self.MAX_LEVEL:
            raise ValueError(f"Startniveau moet tussen {self.MIN_LEVEL} en {self.MAX_LEVEL} liggen.")
        self._student = student
        self._level = start_level
        self._good_streak = 0
        self._bad_streak = 0
        self._mastery: dict[str, float] = {}
        self._mistakes: Counter[Mistake] = Counter()
        self._review: deque[str] = deque()
        self._open_scores: list[float] = []  # stapscores van de oefening die nog bezig is
        self._completed = 0

    # ---------- Observer ----------
    def on_attempt(self, attempt: Attempt) -> None:
        score = attempt.evaluation.score
        self._update_mastery(attempt.methods, score)
        if attempt.step_index == 0:
            self._open_scores = []  # nieuwe oefening (ook als de vorige onderbroken werd)
        self._open_scores.append(score)
        if attempt.completes_question:
            question_score = sum(self._open_scores) / len(self._open_scores)
            self._open_scores = []
            self._completed += 1
            self._update_level(question_score, attempt.difficulty)
        mistake = attempt.evaluation.mistake
        if mistake is not None:
            self._register_mistake(mistake, attempt.methods)

    # ---------- opvragen ----------
    @property
    def student(self) -> str:
        return self._student

    @property
    def level(self) -> int:
        return self._level

    @property
    def completed(self) -> int:
        """Aantal afgeronde oefeningen."""
        return self._completed

    @property
    def good_streak(self) -> int:
        return self._good_streak

    def mastery_of(self, method_id: str) -> float | None:
        """Beheersing van één methode tussen 0 en 1, of None als ze nog niet geoefend is."""
        return self._mastery.get(method_id)

    def mastery(self, node: MethodNode) -> float | None:
        """Gemiddelde beheersing van de geoefende methoden onder een knoop (Composite!)."""
        known = [self._mastery[m.id] for m in node.leaves() if m.id in self._mastery]
        return sum(known) / len(known) if known else None

    def weakest_methods(self, k: int = 3, below: float = 0.6) -> list[str]:
        weak = [(value, method_id) for method_id, value in self._mastery.items() if value < below]
        return [method_id for _, method_id in sorted(weak)[:k]]

    def mistake_count(self, mistake: Mistake) -> int:
        return self._mistakes[mistake]

    def review_queue(self) -> tuple[str, ...]:
        return tuple(self._review)

    def pop_review(self) -> str | None:
        """Volgende methode om te herhalen, of None. Wordt gebruikt door AdaptiveStrategy."""
        return self._review.popleft() if self._review else None

    # ---------- privé ----------
    def _update_mastery(self, methods: frozenset[str], score: float) -> None:
        for method_id in methods:
            old = self._mastery.get(method_id, 0.5)  # onbekend: we starten in het midden
            self._mastery[method_id] = (1 - self.MASTERY_WEIGHT) * old + self.MASTERY_WEIGHT * score

    def _update_level(self, score: float, difficulty: int) -> None:
        if score >= self.GOOD:
            self._bad_streak = 0
            if difficulty < self._level:
                return  # goed gemaakte opfrisser: fijn, maar geen promotie
            self._good_streak += 1
            if self._good_streak >= self.LEVEL_UP_STREAK:
                self._level = min(self.MAX_LEVEL, self._level + 1)
                self._good_streak = 0
        elif score < self.BAD:
            self._good_streak = 0
            self._bad_streak += 1
            if self._bad_streak >= self.LEVEL_DOWN_STREAK:
                self._level = max(self.MIN_LEVEL, self._level - 1)
                self._bad_streak = 0
        else:
            self._bad_streak = 0  # gedeeltelijk juist: geen straf, maar ook geen promotie

    def _register_mistake(self, mistake: Mistake, question_methods: frozenset[str]) -> None:
        self._mistakes[mistake] += 1
        repeated = self._mistakes[mistake] >= self.REVIEW_AFTER
        if repeated or mistake.kind is MistakeKind.SLOWER_METHOD:
            targets = {mistake.expected_method} if mistake.expected_method else set(question_methods)
            for method_id in sorted(targets):
                if method_id not in self._review:
                    self._review.append(method_id)
