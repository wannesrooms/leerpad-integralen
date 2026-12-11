"""Strategy-patroon: verwisselbare regels om de volgende vraag te kiezen.

De QuizSession weet niet welke strategie ze gebruikt; ze roept enkel
next_question() op. Een nieuwe strategie (stap 5: AdaptiveStrategy) is een
nieuwe subklasse, zonder de sessie aan te passen (open-closed).
"""

from __future__ import annotations

import random
from abc import ABC, abstractmethod
from collections.abc import Collection, Sequence

from model.questions import Question


class SelectionStrategy(ABC):
    """Contract voor elke subklasse:
    geeft een vraag uit `pool` die niet in `asked` zit, of None als er geen meer is.
    """

    @abstractmethod
    def next_question(self, pool: Sequence[Question], asked: Collection[str]) -> Question | None:
        ...

    @staticmethod
    def _remaining(pool: Sequence[Question], asked: Collection[str]) -> list[Question]:
        """Gedeelde hulp voor subklassen: de vragen die nog niet gesteld zijn."""
        return [q for q in pool if q.id not in asked]


class FixedOrderStrategy(SelectionStrategy):
    """Van makkelijk naar moeilijk; bij gelijke moeilijkheid alfabetisch op id."""

    def next_question(self, pool: Sequence[Question], asked: Collection[str]) -> Question | None:
        remaining = sorted(self._remaining(pool, asked), key=lambda q: (q.difficulty, q.id))
        return remaining[0] if remaining else None


class RandomStrategy(SelectionStrategy):
    """Willekeurige volgorde. Met een seed is de volgorde herhaalbaar (handig in tests)."""

    def __init__(self, seed: int | None = None) -> None:
        self._random = random.Random(seed)

    def next_question(self, pool: Sequence[Question], asked: Collection[str]) -> Question | None:
        remaining = self._remaining(pool, asked)
        return self._random.choice(remaining) if remaining else None
