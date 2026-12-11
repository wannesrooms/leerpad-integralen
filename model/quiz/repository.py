"""Opslag van quizzen (Repository-patroon, zoals AttemptRepository)."""

from __future__ import annotations

from abc import ABC, abstractmethod

from model.quiz.quiz import Quiz


class QuizRepository(ABC):
    @abstractmethod
    def save(self, quiz: Quiz) -> None:
        """Bewaart de quiz; een bestaande quiz met dezelfde code wordt vervangen."""

    @abstractmethod
    def by_code(self, code: str) -> Quiz | None:
        ...

    @abstractmethod
    def all(self) -> list[Quiz]:
        ...

    @abstractmethod
    def delete(self, code: str) -> None:
        ...


class InMemoryQuizRepository(QuizRepository):
    def __init__(self) -> None:
        self._quizzes: dict[str, Quiz] = {}

    def save(self, quiz: Quiz) -> None:
        self._quizzes[quiz.code] = quiz

    def by_code(self, code: str) -> Quiz | None:
        return self._quizzes.get(code)

    def all(self) -> list[Quiz]:
        return sorted(self._quizzes.values(), key=lambda q: q.code)

    def delete(self, code: str) -> None:
        self._quizzes.pop(code, None)
