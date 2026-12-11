"""Abstracte basisklasse voor alles wat vragen inleest."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

from model.questions import Question


class QuestionImportError(ValueError):
    """Een vraag in het bestand klopt niet. De boodschap noemt de vraag en het probleem."""


class QuestionImporter(ABC):
    @abstractmethod
    def parse(self, text: str) -> list[Question]:
        """Zet de inhoud van een bestand om naar vragen. Gooit QuestionImportError."""

    def load(self, path: str | Path) -> list[Question]:
        """Gedeeld gedrag voor elke importer: bestand lezen en parse() oproepen."""
        with open(path, encoding="utf-8") as f:
            return self.parse(f.read())
