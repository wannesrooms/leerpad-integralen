"""Decorator-patroon: maakt van elke strategie een 'oneindige' strategie.

Zolang er nieuwe vragen zijn, beslist de ingepakte strategie (adaptief, vast, ...).
Zijn alle vragen gesteld, dan komen ze terug:
- nooit een vraag uit de laatste `cooldown` gestelde vragen (niet 'zeer recent');
- uit de overige vragen nemen we een willekeurige steekproef, en daaruit laat
  de ingepakte strategie kiezen. Zo blijft de adaptieve strategie haar werk doen
  (niveau, herhaling), maar is de volgorde niet elke ronde dezelfde.
"""

from __future__ import annotations

import random
from collections.abc import Collection, Sequence

from model.engine.strategies import SelectionStrategy
from model.questions import Question


class EndlessStrategy(SelectionStrategy):
    SAMPLE_SIZE = 8  # uit hoeveel willekeurige kandidaten de ingepakte strategie kiest

    def __init__(self, inner: SelectionStrategy, cooldown: int | None = None,
                 seed: int | None = None) -> None:
        self._inner = inner  # aggregatie: de strategie die we 'versieren'
        self._cooldown = cooldown
        self._random = random.Random(seed)

    def next_question(self, pool: Sequence[Question], asked: Collection[str]) -> Question | None:
        if not pool:
            return None
        # 1. eerst alle nieuwe vragen, in de volgorde van de ingepakte strategie
        question = self._inner.next_question(pool, asked)
        if question is not None:
            return question

        # 2. alles is gesteld: herhalen, maar niet wat zeer recent was
        recent = set(self._recent(list(asked), len(pool)))
        candidates = [q for q in pool if q.id not in recent] or list(pool)
        # hoogstens de helft van de kandidaten, anders kiest bv. 'vast' altijd dezelfde
        size = min(self.SAMPLE_SIZE, max(1, len(candidates) // 2))
        sample = self._random.sample(candidates, size)
        # asked=() : binnen de steekproef mag de ingepakte strategie alles kiezen
        return self._inner.next_question(sample, ()) or sample[0]

    def _recent(self, asked: list[str], pool_size: int) -> list[str]:
        """De laatst gestelde vragen. Standaard de helft van de vragenbank, max. 30."""
        cooldown = self._cooldown if self._cooldown is not None else min(30, pool_size // 2)
        cooldown = min(cooldown, pool_size - 1)  # er moet altijd iets overblijven
        return asked[-cooldown:] if cooldown > 0 else []
