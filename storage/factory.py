"""Abstract Factory: kiest in één keer de hele familie van opslag-klassen.

Lokaal (PyCharm)  -> SqliteStorageFactory:   data/resultaten.sqlite + data/eigen_vragen.json
Online (Streamlit) -> PostgresStorageFactory: alles in de online databank

De repositories van één fabriek horen bij elkaar (zelfde bestand of zelfde databank);
zo kan het niet gebeuren dat pogingen in SQLite en quizzen in Postgres terechtkomen.
choose_factory() beslist welke fabriek: is er een databank-URL ingesteld, dan Postgres.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

from model.accounts import TeacherRepository
from model.learner import AttemptRepository
from model.questions import OwnQuestionRepository
from model.quiz import QuizRepository

RESULTS = "resultaten.sqlite"
OWN_QUESTIONS = "eigen_vragen.json"


class StorageFactory(ABC):
    @abstractmethod
    def attempts(self) -> AttemptRepository: ...

    @abstractmethod
    def quizzes(self) -> QuizRepository: ...

    @abstractmethod
    def own_questions(self) -> OwnQuestionRepository: ...

    @abstractmethod
    def teachers(self) -> TeacherRepository: ...

    @abstractmethod
    def description(self) -> str:
        """Korte tekst voor het lerarenscherm: waar staan de gegevens?"""

    @property
    def is_online(self) -> bool:
        return False


class SqliteStorageFactory(StorageFactory):
    def __init__(self, data_folder: str | Path) -> None:
        self._folder = Path(data_folder)

    def attempts(self) -> AttemptRepository:
        from storage.sqlite_repository import SqliteAttemptRepository
        return SqliteAttemptRepository(self._folder / RESULTS)

    def quizzes(self) -> QuizRepository:
        from storage.sqlite_quiz_repository import SqliteQuizRepository
        return SqliteQuizRepository(self._folder / RESULTS)

    def own_questions(self) -> OwnQuestionRepository:
        from storage.json_question_store import JsonQuestionStore
        return JsonQuestionStore(self._folder / OWN_QUESTIONS)

    def teachers(self) -> TeacherRepository:
        from storage.sqlite_teacher_repository import SqliteTeacherRepository
        return SqliteTeacherRepository(self._folder / RESULTS)

    def description(self) -> str:
        return f"lokaal: data/{RESULTS} en data/{OWN_QUESTIONS}"


class PostgresStorageFactory(StorageFactory):
    def __init__(self, url: str) -> None:
        # pas hier importeren: lokaal zonder databank heb je psycopg niet nodig
        from storage.postgres import PostgresDatabase
        self._database = PostgresDatabase(url)

    def attempts(self) -> AttemptRepository:
        from storage.postgres import PostgresAttemptRepository
        return PostgresAttemptRepository(self._database)

    def quizzes(self) -> QuizRepository:
        from storage.postgres import PostgresQuizRepository
        return PostgresQuizRepository(self._database)

    def own_questions(self) -> OwnQuestionRepository:
        from storage.postgres import PostgresQuestionStore
        return PostgresQuestionStore(self._database)

    def teachers(self) -> TeacherRepository:
        from storage.postgres import PostgresTeacherRepository
        return PostgresTeacherRepository(self._database)

    def description(self) -> str:
        return "online databank (Postgres)"

    @property
    def is_online(self) -> bool:
        return True


def choose_factory(database_url: str | None, data_folder: str | Path) -> StorageFactory:
    """Postgres als er een URL is (secrets op Streamlit Cloud), anders SQLite."""
    if database_url and database_url.strip():
        return PostgresStorageFactory(database_url.strip())
    return SqliteStorageFactory(data_folder)
