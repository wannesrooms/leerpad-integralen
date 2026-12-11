"""Kleine, onveranderlijke gegevensklassen (de Python-tegenhanger van een struct).

@dataclass(frozen=True) maakt __init__, __eq__ en __repr__ automatisch en
verbiedt wijzigen na constructie. __post_init__ controleert de invarianten.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Verdict(Enum):
    CORRECT = "correct"
    PARTIAL = "gedeeltelijk"
    WRONG = "fout"

    @classmethod
    def from_score(cls, raw_score: float) -> Verdict:
        """Oordeel op basis van de score vóór hintaftrek."""
        if raw_score >= 1.0:
            return cls.CORRECT
        if raw_score > 0.0:
            return cls.PARTIAL
        return cls.WRONG


class MistakeKind(Enum):
    WRONG_METHOD = "verkeerde methode"
    SLOWER_METHOD = "juiste maar tragere methode"
    TOO_VAGUE = "te algemeen (familie i.p.v. methode)"
    UNKNOWN_METHOD = "onbekende methode"
    WRONG_OPTION = "verkeerde optie"
    WRONG_EXPRESSION = "verkeerde uitkomst"
    UNREADABLE = "onleesbaar antwoord"


def _check_unit_interval(value: float, what: str) -> None:
    if not 0.0 <= value <= 1.0:
        raise ValueError(f"{what} moet tussen 0 en 1 liggen, niet {value}.")


@dataclass(frozen=True)
class Hint:
    text_latex: str
    penalty: float = 0.1  # wordt van de score afgetrokken als de hint gebruikt is

    def __post_init__(self) -> None:
        _check_unit_interval(self.penalty, "Hint.penalty")


@dataclass(frozen=True)
class Option:
    """Eén keuzemogelijkheid in een meerkeuzestap, met een eigen score."""

    label_latex: str
    score: float = 0.0
    feedback: str = ""

    def __post_init__(self) -> None:
        _check_unit_interval(self.score, "Option.score")


@dataclass(frozen=True)
class AcceptedMethod:
    """Een methode die als (gedeeltelijk) juist aanvaard wordt. 1.0 = de snelste."""

    method_id: str
    quality: float
    feedback: str = ""

    def __post_init__(self) -> None:
        if not 0.0 < self.quality <= 1.0:
            raise ValueError(f"AcceptedMethod.quality moet in (0, 1] liggen, niet {self.quality}.")


@dataclass(frozen=True)
class Response:
    """Wat de leerling antwoordde: een tekst, of de index van een meerkeuzeoptie."""

    value: str | int
    hints_used: int = 0

    def __post_init__(self) -> None:
        if self.hints_used < 0:
            raise ValueError("hints_used kan niet negatief zijn.")


@dataclass(frozen=True)
class Mistake:
    """Welke fout er gemaakt werd. Later gebruikt om herhalingsoefeningen te kiezen."""

    kind: MistakeKind
    expected_method: str | None = None
    given_method: str | None = None


@dataclass(frozen=True)
class Evaluation:
    """Het resultaat van het beoordelen van één stap."""

    score: float
    verdict: Verdict
    feedback: str = ""
    mistake: Mistake | None = None

    def __post_init__(self) -> None:
        _check_unit_interval(self.score, "Evaluation.score")
