"""Interface voor de opslag van eigen vragen van leraren (Repository-patroon).

Zoals AttemptRepository en QuizRepository: het model zegt WAT er moet kunnen,
storage/ beslist HOE (een JSON-bestand lokaal, een tabel in Postgres online).
Een record heeft hetzelfde formaat als een vraag in data/questions.json.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class OwnQuestionRepository(ABC):
    @abstractmethod
    def version(self) -> int:
        """Verandert telkens er een vraag bijkomt, verandert of verdwijnt (ook door een ander proces).

        De QuizService leest de vragen enkel opnieuw in als dit getal veranderd is.
        """

    @abstractmethod
    def records(self) -> list[dict[str, Any]]:
        """Alle eigen vragen, oudste eerst."""

    @abstractmethod
    def add(self, record: dict[str, Any]) -> None:
        """Bewaart een nieuwe vraag. ValueError als de id al bestaat."""

    @abstractmethod
    def update(self, record: dict[str, Any]) -> None:
        """Vervangt de vraag met dezelfde id (bewerken, goedkeuren, archiveren).

        De volgorde blijft dezelfde en version() verandert. KeyError als de id niet bestaat.
        """

    @abstractmethod
    def delete(self, question_id: str) -> None:
        """Wist de vraag definitief (enkel de beheerder, vanuit het archief)."""

    def ids(self) -> set[str]:
        return {record["id"] for record in self.records()}
