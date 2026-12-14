"""Opslag buiten het geheugen (implementaties van de repository-interfaces uit model/).

De Postgres-klassen staan in storage/postgres.py en worden enkel ingeladen als er een
databank ingesteld is (zie storage/factory.py), zodat je lokaal geen psycopg nodig hebt.
"""

from storage.factory import (
    PostgresStorageFactory,
    SqliteStorageFactory,
    StorageFactory,
    choose_factory,
)
from storage.json_question_store import JsonQuestionStore
from storage.sqlite_quiz_repository import SqliteQuizRepository
from storage.sqlite_repository import SqliteAttemptRepository
from storage.sqlite_teacher_repository import SqliteTeacherRepository

__all__ = [
    "SqliteAttemptRepository", "SqliteQuizRepository", "JsonQuestionStore", "SqliteTeacherRepository",
    "StorageFactory", "SqliteStorageFactory", "PostgresStorageFactory", "choose_factory",
]
