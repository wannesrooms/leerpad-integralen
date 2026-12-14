"""Adapter: de eigen vragen van leraren als ReviewSource, voor hetzelfde controlescherm als beheer.py.

Alles loopt via de QuizService met de ingelogde beheerder, dus de rechten blijven gelden.
Verschillen met de vragenbank: 'Afwijzen' vraagt een opmerking voor de leraar, en
'verwijderen' archiveert (de vraag blijft bewaard en kan terug).
"""

from __future__ import annotations

from typing import Any

from model.accounts import Teacher
from model.methods import MethodCatalog
from model.questions import ReviewStatus
from service.quiz_service import QuizService
from service.review import AnswerCheck, ReviewSource


class OwnQuestionReviewSource(ReviewSource):
    send_back_label = "❌ Afwijzen"
    asks_note = True
    remove_label = "🗑 Archiveren"
    remove_question = "archiveren? Ze verdwijnt uit alle quizzen; je kan ze terugzetten uit het archief."
    hidden_fields = ("status", "owner", "author", "archived", "review_note")

    def __init__(self, service: QuizService, teacher: Teacher, owner_name=None) -> None:
        if not teacher.is_admin:
            raise PermissionError("Enkel de beheerder controleert eigen vragen.")
        self._service = service
        self._teacher = teacher
        self._owner_name = owner_name or (lambda username, author: author or username or "geen eigenaar")

    def catalog(self) -> MethodCatalog:
        return self._service.catalog()

    def ids(self) -> list[str]:
        return [q.id for q in self._service.own_questions(self._teacher)]

    def get(self, question_id: str) -> dict[str, Any]:
        return self._service.own_record(question_id, self._teacher)

    def status(self, question_id: str) -> str:
        own = self._service.own_question(question_id)
        return own.status.value if own else ReviewStatus.PENDING.value

    def statuses(self) -> tuple[str, ...]:
        return tuple(s.value for s in ReviewStatus)  # te controleren, goedgekeurd, afgewezen

    def check(self, record: dict[str, Any]) -> list[AnswerCheck]:
        return self._service.check_own_record(record)

    def source_text(self, record: dict[str, Any]) -> str:
        return f"van: {self._owner_name(record.get('owner', ''), record.get('author', ''))}"

    def note(self, question_id: str) -> str:
        own = self._service.own_question(question_id)
        return own.review_note if own else ""

    def approve(self, question_id: str) -> None:
        self._service.approve_own_question(question_id, self._teacher)

    def send_back(self, question_id: str, note: str = "") -> None:
        self._service.reject_own_question(question_id, self._teacher, note)

    def remove(self, question_id: str) -> None:
        self._service.archive_own_question(question_id, self._teacher)

    def update(self, question_id: str, record: dict[str, Any]) -> None:
        self._service.replace_own_record(question_id, record, self._teacher)
