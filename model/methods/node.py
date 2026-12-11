"""Abstracte basisklasse voor elke knoop in de methodenboom."""

from __future__ import annotations

import unicodedata
from abc import ABC, abstractmethod
from collections.abc import Iterator
from difflib import SequenceMatcher
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # enkel voor type hints, vermijdt een circulaire import
    from model.methods.method import Method


def normalize(text: str) -> str:
    """Maakt tekst vergelijkbaar: kleine letters, zonder accenten en dubbele spaties.

    'Partiële  Integratie' wordt 'partiele integratie'.
    """
    decomposed = unicodedata.normalize("NFKD", text)
    without_accents = "".join(c for c in decomposed if not unicodedata.combining(c))
    return " ".join(without_accents.lower().split())


class MethodNode(ABC):
    """Gemeenschappelijke interface voor een methodenfamilie en een concrete methode.

    Composite-patroon: overal waar een MethodNode verwacht wordt, mag zowel een
    MethodFamily als een Method staan (Liskov).
    Invariant: id is een niet-lege tekst en verandert nooit.
    """

    def __init__(self, method_id: str, name: str, aliases: tuple[str, ...] = ()) -> None:
        if not method_id or not method_id.strip():
            raise ValueError("Een methode of familie heeft een niet-lege id nodig.")
        if not name or not name.strip():
            raise ValueError(f"Knoop '{method_id}' heeft geen naam.")
        self._id = method_id
        self._name = name
        self._aliases = tuple(aliases)

    # --- alleen-lezen eigenschappen (Python-versie van een const getter) ---
    @property
    def id(self) -> str:
        return self._id

    @property
    def name(self) -> str:
        return self._name

    @property
    def aliases(self) -> tuple[str, ...]:
        return self._aliases

    # --- gedrag dat elke subklasse moet invullen ---
    @abstractmethod
    def leaves(self) -> list[Method]:
        """Alle concrete methoden (bladeren) in deze knoop."""

    def walk(self) -> Iterator[MethodNode]:
        """Overloopt deze knoop en alles eronder. Een blad geeft enkel zichzelf."""
        yield self

    # --- gedeeld gedrag ---
    def contains(self, method_id: str) -> bool:
        """Is method_id deze knoop zelf of een knoop eronder?"""
        return any(node.id == method_id for node in self.walk())

    def match_score(self, text: str) -> float:
        """Hoe goed past wat de leerling typte bij deze knoop? Tussen 0 en 1.

        Volgorde van voorkeur:
        - exact gelijk aan de naam of een alias: 1.0
        - begin van een woord ('tan' in 't = tan x'): tussen 0.8 en 1.0
        - ergens midden in een woord ('tan' in 'boogtangens'): tussen 0.6 en 0.8
        - anders de gelijkenis van difflib (vangt tikfouten op)
        """
        query = normalize(text)
        if not query:
            return 0.0
        best = 0.0
        for candidate in (self._name, *self._aliases):
            cand = normalize(candidate)
            if query == cand:
                return 1.0
            fraction = len(query) / len(cand)
            if cand.startswith(query) or f" {query}" in cand:
                score = 0.8 + 0.2 * fraction
            elif query in cand:
                score = 0.6 + 0.2 * fraction
            else:
                score = SequenceMatcher(None, query, cand).ratio()
            best = max(best, score)
        return best

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self._id!r})"
