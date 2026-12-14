"""Een vraag: een integraal met één of meer stappen."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from enum import Enum

from model.mathexpr import MathExpression
from model.questions.step import Step


class Skill(Enum):
    """Waarop de leraar kan filteren."""

    METHOD_CHOICE = "oplossingsmethode"
    FULL_SOLUTION = "volledige uitwerking"


class Question:
    """Een vraag rond één integraal. Een gewone vraag heeft één stap, een meerstapsvraag meer.

    Compositie: de stappen horen bij deze vraag (ze worden hier als tuple bewaard
    en kunnen van buitenaf niet gewijzigd worden).
    """

    def __init__(
            self,
            question_id: str,
            integral: MathExpression,
            steps: Sequence[Step],
            difficulty: int,
            skill: Skill,
            target_methods: Iterable[str] = (),
            author: str = "",
            approved: bool = False,
    ) -> None:
        if not question_id:
            raise ValueError("Een vraag heeft een id nodig.")
        if not steps:
            raise ValueError(f"Vraag '{question_id}' heeft geen stappen.")
        if not 1 <= difficulty <= 5:
            raise ValueError(f"Moeilijkheid moet tussen 1 en 5 liggen, niet {difficulty}.")
        self._id = question_id
        self._integral = integral
        self._steps = tuple(steps)
        self._difficulty = difficulty
        self._skill = skill
        self._target_methods = frozenset(target_methods)
        self._author = author
        self._approved = approved

    @property
    def id(self) -> str:
        return self._id

    @property
    def integral(self) -> MathExpression:
        return self._integral

    @property
    def difficulty(self) -> int:
        return self._difficulty

    @property
    def skill(self) -> Skill:
        return self._skill

    @property
    def target_methods(self) -> frozenset[str]:
        """Methoden die deze vraag oefent; gebruikt voor 'enkel geziene methoden'."""
        return self._target_methods

    @property
    def author(self) -> str:
        return self._author

    @property
    def approved(self) -> bool:
        """Goedgekeurd: status "goedgekeurd" in de JSON (beheer.py, of de beheerder in het lerarenscherm)."""
        return self._approved

    def steps(self) -> tuple[Step, ...]:
        return self._steps

    def step_count(self) -> int:
        return len(self._steps)

    def is_multistep(self) -> bool:
        return len(self._steps) > 1

    def step_kinds(self) -> set[type[Step]]:
        """Welke soorten stappen erin zitten, bv. voor de filter 'enkel meerkeuze'."""
        return {type(step) for step in self._steps}

    def without_final_answer(self) -> Question | None:
        """Dezelfde vraag, maar enkel met de stappen over de aanpak (methode, meerkeuze).

        Geeft None als er dan niets overblijft (een vraag die enkel een primitieve vraagt).
        Het origineel blijft ongewijzigd: we maken een nieuw Question-object.
        """
        steps = [step for step in self._steps if not step.asks_final_answer]
        if not steps:
            return None
        if len(steps) == len(self._steps):
            return self
        return Question(self._id, self._integral, steps, self._difficulty,
                        Skill.METHOD_CHOICE, self._target_methods, self._author, self._approved)

    def __repr__(self) -> str:
        return f"Question({self._id!r}, {self.step_count()} stap(pen))"
