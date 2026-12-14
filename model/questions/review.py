"""Eigen vragen van leraren: wie maakte ze, en wat zei de beheerder ervan?

Een eigen vraag is een gewone Question plus wat gegevens uit haar record:
- owner:    gebruikersnaam van de leraar die ze maakte ("" = geen eigenaar, enkel de beheerder)
- status:   te controleren -> goedgekeurd of afgewezen (de beheerder beslist)
- archived: 'verwijderd' door een leraar. Ze verdwijnt uit quizzen en lijsten, maar blijft
            bewaard, zodat resultaten van leerlingen kloppen en de beheerder ze kan terugzetten.

Of een vraag in een quiz mag, hangt af van de quiz: 'enkel goedgekeurde vragen' aan of uit.
Afgewezen en gearchiveerde vragen komen nooit in een quiz.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any

from model.questions.question import Question


class ReviewStatus(Enum):
    PENDING = "te controleren"
    APPROVED = "goedgekeurd"
    REJECTED = "afgewezen"

    @property
    def icon(self) -> str:
        return {"te controleren": "⏳", "goedgekeurd": "✅", "afgewezen": "❌"}[self.value]

    @classmethod
    def parse(cls, value: Any) -> ReviewStatus:
        """Ook oudere of andere waarden ('aan te passen' uit beheer.py) worden begrepen."""
        if value == "aan te passen":
            return cls.REJECTED
        try:
            return cls(value)
        except ValueError:
            return cls.PENDING


@dataclass(frozen=True)
class OwnQuestion:
    question: Question
    owner: str
    status: ReviewStatus
    archived: bool = False
    review_note: str = ""   # uitleg van de beheerder bij een afwijzing
    author: str = ""        # naam van de leraar, zoals anderen ze zien

    @property
    def id(self) -> str:
        return self.question.id

    @property
    def usable(self) -> bool:
        """Mag ze in een quiz komen (als de filters kloppen)? Niet afgewezen en niet gearchiveerd."""
        return not self.archived and self.status is not ReviewStatus.REJECTED

    @classmethod
    def from_record(cls, question: Question, record: dict[str, Any]) -> OwnQuestion:
        return cls(question,
                   owner=str(record.get("owner", "")),
                   status=ReviewStatus.parse(record.get("status")),
                   archived=bool(record.get("archived", False)),
                   review_note=str(record.get("review_note", "")),
                   author=str(record.get("author", "")))


def migrate_record(record: dict[str, Any]) -> dict[str, Any] | None:
    """Vult de nieuwe velden aan in een record van vóór de leraaraccounts.

    Geeft het aangepaste record terug, of None als er niets te doen was. Oude eigen vragen
    waren meteen 'goedgekeurd' en hebben geen eigenaar: dat blijft zo (ze zitten misschien
    al in quizzen); de beheerder kan ze later aan een leraar toewijzen.
    """
    changed = dict(record)
    changed.setdefault("owner", "")
    changed.setdefault("archived", False)
    changed["status"] = ReviewStatus.parse(record.get("status", ReviewStatus.APPROVED.value)).value
    return None if changed == record else changed
