"""Vragen nakijken: één interface voor de vragenbank (beheer.py) en de eigen vragen van leraren.

Het controlescherm (ui/review_screen.py) toont en bewerkt ruwe JSON-records en weet niet
waar ze vandaan komen. Twee implementaties:
- QuestionBankEditor          data/questions.json, lokaal (beheer.py)
- OwnQuestionReviewSource     eigen vragen van leraren, online (lerarenscherm, beheerder)
Zo ziet en werkt het controleren overal hetzelfde (Strategy / Adapter, en OCP: een nieuwe
bron van vragen vraagt geen aanpassing van het scherm).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

from model.methods import MethodCatalog

STATUS_ICON = {"te controleren": "⏳", "goedgekeurd": "✅", "aan te passen": "✏️", "afgewezen": "❌"}


@dataclass(frozen=True)
class AnswerCheck:
    """Resultaat van de controle van één antwoordstap."""

    step_number: int  # 1, 2, ... zoals de leerling de stappen ziet
    expected: str
    correct: bool


class ReviewSource(ABC):
    # ---------- wat het scherm toont ----------
    send_back_label = "✏️ Aan te passen"   # tweede knop naast 'Goedkeuren'
    asks_note = False                       # vraagt die knop een opmerking (voor de leraar)?
    remove_label = "🗑 Verwijderen"
    remove_question = "definitief verwijderen?"
    hidden_fields: tuple[str, ...] = ("status",)  # niet in de JSON-editor (via knoppen)

    @abstractmethod
    def catalog(self) -> MethodCatalog: ...

    @abstractmethod
    def ids(self) -> list[str]: ...

    @abstractmethod
    def get(self, question_id: str) -> dict[str, Any]:
        """Een kopie van het record; wijzigen gaat enkel via update()."""

    @abstractmethod
    def status(self, question_id: str) -> str: ...

    @abstractmethod
    def statuses(self) -> tuple[str, ...]:
        """Alle statussen; de eerste is 'nog te controleren'."""

    @abstractmethod
    def check(self, record: dict[str, Any]) -> list[AnswerCheck]:
        """Controleert elk verwacht antwoord. QuestionImportError als de vraag niet in te lezen is."""

    def source_text(self, record: dict[str, Any]) -> str:
        """Bron of maker van de vraag, voor onder de integraal."""
        return f"bron: {record.get('author', '?')}"

    def note(self, question_id: str) -> str:
        """Opmerking bij de vraag (bv. waarom ze afgewezen is)."""
        return ""

    # ---------- wat het scherm doet ----------
    @abstractmethod
    def approve(self, question_id: str) -> None: ...

    @abstractmethod
    def send_back(self, question_id: str, note: str = "") -> None:
        """Niet goed zo: 'aan te passen' (vragenbank) of 'afgewezen' (eigen vraag)."""

    @abstractmethod
    def remove(self, question_id: str) -> None: ...

    @abstractmethod
    def update(self, question_id: str, record: dict[str, Any]) -> None:
        """Vervangt de vraag (na controle). QuestionImportError of ValueError bij een fout."""
