"""Interface voor de opslag van pogingen (Repository-patroon).

Het model bepaalt WAT er bewaard moet worden; de map storage/ bepaalt HOE
(SQLite nu, later eventueel een online database). Zo hangt het model niet af
van een database (dependency inversion), en kun je in tests een lijst gebruiken.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime

from model.learner.attempt import Attempt


class AttemptRepository(ABC):
    @abstractmethod
    def save(self, attempt: Attempt) -> None:
        """Bewaart één beoordeelde poging."""

    @abstractmethod
    def register_student(self, class_code: str, student: str, at: datetime) -> None:
        """Noteert dat een leerling met een quiz begon (ook als die nog niets antwoordde)."""

    @abstractmethod
    def attempts(self, class_code: str) -> list[Attempt]:
        """Alle pogingen in deze klas, oudste eerst."""

    @abstractmethod
    def students(self, class_code: str) -> dict[str, datetime]:
        """{leerling: laatste keer gestart} voor deze klas."""

    @abstractmethod
    def class_codes(self) -> list[str]:
        """Alle klascodes waarin al iemand gestart is, nieuwste eerst."""

    @abstractmethod
    def clear(self, class_code: str) -> None:
        """Wist alles van één klas (bv. na de les)."""


class InMemoryAttemptRepository(AttemptRepository):
    """Eenvoudigste implementatie: alles in een lijst. Voor tests, of zonder database."""

    def __init__(self) -> None:
        self._attempts: list[Attempt] = []
        self._students: dict[tuple[str, str], datetime] = {}

    def save(self, attempt: Attempt) -> None:
        self._attempts.append(attempt)

    def register_student(self, class_code: str, student: str, at: datetime) -> None:
        self._students[(class_code, student)] = at

    def attempts(self, class_code: str) -> list[Attempt]:
        return sorted((a for a in self._attempts if a.quiz_code == class_code),
                      key=lambda a: a.timestamp)

    def students(self, class_code: str) -> dict[str, datetime]:
        return {name: at for (code, name), at in self._students.items() if code == class_code}

    def class_codes(self) -> list[str]:
        latest: dict[str, datetime] = {}
        for (code, _), at in self._students.items():
            latest[code] = max(at, latest.get(code, at))
        return sorted(latest, key=latest.get, reverse=True)

    def clear(self, class_code: str) -> None:
        self._attempts = [a for a in self._attempts if a.quiz_code != class_code]
        self._students = {k: v for k, v in self._students.items() if k[0] != class_code}
