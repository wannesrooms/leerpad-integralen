"""Filters van de leraar (Composite-patroon).

Elk criterium is een eigen klasse met één methode: accepts(vraag) -> bool.
AllOf combineert er meerdere tot één filter, en is zelf ook een QuestionFilter.
Een nieuw criterium = een nieuwe subklasse; bestaande code blijft dicht (open-closed).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterable, Sequence

from model.questions import Question


class QuestionFilter(ABC):
    @abstractmethod
    def accepts(self, question: Question) -> bool:
        """Mag deze vraag in de quiz?"""

    def apply(self, questions: Iterable[Question]) -> list[Question]:
        """Gedeelde hulp: alle vragen die door de filter raken, in dezelfde volgorde."""
        return [q for q in questions if self.accepts(q)]


class AllOf(QuestionFilter):
    """Composite: een vraag raakt erdoor als ze door ALLE onderdelen raakt.

    Zonder onderdelen raakt alles erdoor (de lege filter).
    """

    def __init__(self, parts: Sequence[QuestionFilter] = ()) -> None:
        self._parts = list(parts)

    def add(self, part: QuestionFilter) -> AllOf:
        self._parts.append(part)
        return self

    def parts(self) -> tuple[QuestionFilter, ...]:
        return tuple(self._parts)

    def accepts(self, question: Question) -> bool:
        return all(part.accepts(question) for part in self._parts)


class SeenMethodsFilter(QuestionFilter):
    """Enkel vragen waarvan ALLE doelmethoden al in de les gezien zijn."""

    def __init__(self, seen: Iterable[str]) -> None:
        self._seen = frozenset(seen)

    def accepts(self, question: Question) -> bool:
        return question.target_methods <= self._seen


class FocusMethodsFilter(QuestionFilter):
    """Enkel vragen die minstens één van deze methoden oefenen (bv. 'vandaag: partiële integratie')."""

    def __init__(self, focus: Iterable[str]) -> None:
        self._focus = frozenset(focus)

    def accepts(self, question: Question) -> bool:
        return bool(question.target_methods & self._focus)


class DifficultyFilter(QuestionFilter):
    def __init__(self, minimum: int = 1, maximum: int = 5) -> None:
        if minimum > maximum:
            raise ValueError("Het minimumniveau is groter dan het maximum.")
        self._min, self._max = minimum, maximum

    def accepts(self, question: Question) -> bool:
        return self._min <= question.difficulty <= self._max


class ApprovedFilter(QuestionFilter):
    """Enkel goedgekeurde vragen (beheer.py voor de vragenbank, de beheerder voor eigen vragen)."""

    def accepts(self, question: Question) -> bool:
        return question.approved


class ExcludeFilter(QuestionFilter):
    """De leraar haalt bepaalde vragen met de hand uit de quiz."""

    def __init__(self, question_ids: Iterable[str]) -> None:
        self._ids = frozenset(question_ids)

    def accepts(self, question: Question) -> bool:
        return question.id not in self._ids
