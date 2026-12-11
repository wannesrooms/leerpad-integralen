"""De adaptieve strategie: kiest de volgende vraag op basis van het leerlingprofiel."""

from __future__ import annotations

import random
from collections.abc import Collection, Sequence

from model.engine.strategies import SelectionStrategy
from model.learner import StudentProfile
from model.questions import Question


class AdaptiveStrategy(SelectionStrategy):
    """Volgorde van voorkeur (niveau = profile.level):
    1. herhaling: een methode uit de herhalingswachtrij, liefst één niveau lager,
       nooit boven het niveau;
    2. een zwakke methode, op het niveau of één lager;
    3. opfrisser: met kans REFRESH_CHANCE een vraag van één niveau lager;
    4. een vraag op het niveau.

    Plafond: nooit een vraag boven niveau + 1 (en +1 enkel als er op het niveau zelf te
    weinig vragen zijn). Alleen als de quiz van de leraar NIETS lagers bevat (bv. enkel
    niveau 4-5), komt de makkelijkste vraag die er wel is.

    WAT er komt (herhaling, opfrisser, niveau) is adaptief; WELKE vraag het wordt binnen
    die groep, is willekeurig, met liefst een andere methode dan de vorige VARIETY vragen.
    Met een seed is alles herhaalbaar (tests).
    """

    VARIETY = 2           # zoveel vorige vragen tellen mee voor 'niet weer dezelfde methode'
    MIN_CHOICES = 6       # minder kandidaten op het niveau: soms ook een niveau ernaast
    REFRESH_CHANCE = 0.2  # kans op een opfrisser van een niveau lager

    def __init__(self, profile: StudentProfile, seed: int | None = None) -> None:
        self._profile = profile
        self._random = random.Random(seed)

    def next_question(self, pool: Sequence[Question], asked: Collection[str]) -> Question | None:
        remaining = self._remaining(pool, asked)
        if not remaining:
            return None
        level = self._profile.level
        recent = self._recent_methods(pool, asked)

        # 1. herhaling van een methode waarop de leerling fouten maakte
        while (method_id := self._profile.pop_review()) is not None:
            candidates = [q for q in remaining
                          if method_id in q.target_methods and q.difficulty <= level]
            if candidates:
                return self._random.choice(self._ring(candidates, level - 1))

        # 2. zwakke methoden oefenen: op het niveau of één lager, nooit erboven
        weak = set(self._profile.weakest_methods())
        candidates = [q for q in remaining
                      if q.target_methods & weak and level - 1 <= q.difficulty <= level]
        if candidates:
            return self._random.choice(self._ring(candidates, level))

        # 3. af en toe een opfrisser van een niveau lager
        if level > 1 and self._random.random() < self.REFRESH_CHANCE:
            lower = [q for q in remaining if q.difficulty == level - 1]
            if lower:
                return self._pick_varied(lower, recent)

        # 4. het niveau zelf (plafond: niveau + 1)
        capped = [q for q in remaining if q.difficulty <= level + 1]
        if not capped:  # de quiz heeft enkel moeilijkere vragen: de makkelijkste die er is
            lowest = min(q.difficulty for q in remaining)
            return self._pick_varied([q for q in remaining if q.difficulty == lowest], recent)
        return self._pick_varied(self._ring(capped, level, widen=True), recent)

    # ---------- hulpmethoden ----------
    def _ring(self, questions: Sequence[Question], target_level: int,
              widen: bool = False) -> list[Question]:
        """De vragen die het dichtst bij target_level liggen; bij gelijke afstand de lagere.

        widen=True: zijn dat er maar k < MIN_CHOICES, dan geven we met kans
        1 - k / MIN_CHOICES de volgende ring terug (liefst lager, anders hoger).
        """
        def key(q: Question) -> tuple[int, bool]:
            return abs(q.difficulty - target_level), q.difficulty > target_level

        best = min(key(q) for q in questions)
        ring = [q for q in questions if key(q) == best]
        if widen and len(ring) < self.MIN_CHOICES:
            further = sorted({key(q) for q in questions if key(q) > best})
            if further and self._random.random() >= len(ring) / self.MIN_CHOICES:
                return [q for q in questions if key(q) == further[0]]
        return ring

    def _pick_varied(self, candidates: Sequence[Question], recent: set[str]) -> Question:
        """Willekeurig, liefst een vraag zonder de methoden van de vorige vragen."""
        fresh = [q for q in candidates if not q.target_methods & recent]
        return self._random.choice(fresh or list(candidates))

    def _recent_methods(self, pool: Sequence[Question], asked: Collection[str]) -> set[str]:
        """De methoden van de laatste VARIETY gestelde vragen."""
        last = list(asked)[-self.VARIETY:]
        by_id = {q.id: q for q in pool}
        return {m for qid in last if qid in by_id for m in by_id[qid].target_methods}
