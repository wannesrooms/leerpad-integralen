"""Opslag van de geregistreerde leraren (Repository-patroon, zoals QuizRepository).

Lokaal in data/resultaten.sqlite, online in de Postgres-databank (zie storage/).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class TeacherRecord:
    username: str      # naam in kleine letters, uniek
    name: str          # zoals de leraar hem intypte
    pin_hash: str
    salt: str
    created: datetime


class TeacherRepository(ABC):
    @abstractmethod
    def add(self, record: TeacherRecord) -> None:
        """Bewaart een nieuwe leraar. ValueError als de gebruikersnaam al bestaat."""

    @abstractmethod
    def get(self, username: str) -> TeacherRecord | None:
        ...

    @abstractmethod
    def all(self) -> list[TeacherRecord]:
        """Alle leraren, op naam."""

    @abstractmethod
    def update(self, record: TeacherRecord) -> None:
        """Vervangt naam, pincode en zout (bv. een nieuwe pincode). KeyError als hij niet bestaat."""


class InMemoryTeacherRepository(TeacherRepository):
    def __init__(self) -> None:
        self._records: dict[str, TeacherRecord] = {}

    def add(self, record: TeacherRecord) -> None:
        if record.username in self._records:
            raise ValueError(f"'{record.name}' bestaat al.")
        self._records[record.username] = record

    def get(self, username: str) -> TeacherRecord | None:
        return self._records.get(username)

    def all(self) -> list[TeacherRecord]:
        return sorted(self._records.values(), key=lambda r: r.username)

    def update(self, record: TeacherRecord) -> None:
        if record.username not in self._records:
            raise KeyError(record.username)
        self._records[record.username] = record
