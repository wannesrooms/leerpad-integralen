"""De facade tussen de controllers en het model."""

from service.quiz_service import PRACTICE, ImportReport, QuizService

__all__ = ["PRACTICE", "ImportReport", "QuizService"]
