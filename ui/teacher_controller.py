"""Controller (MVC) voor het lerarenscherm: klas kiezen, quiz instellen, eigen vragen, overzicht."""

from __future__ import annotations

from collections.abc import MutableMapping
from typing import Any

from model.classroom import StudentProgress
from model.methods import MethodNode
from model.questions import Question
from model.quiz import Quiz
from service import QuizService
from service.own_questions import OwnQuestionDraft


class TeacherController:
    CLASS_KEY = "teacher_class_code"
    MESSAGE_KEY = "teacher_message"  # (soort, tekst) om na st.rerun() te tonen

    def __init__(self, service: QuizService, state: MutableMapping[str, Any]) -> None:
        self._service = service
        self._state = state

    # ---------- klas ----------
    def class_codes(self) -> list[str]:
        """Klascodes met resultaten of met een quiz, zonder dubbels."""
        codes = self._service.class_codes() + [q.code for q in self._service.quizzes()]
        return list(dict.fromkeys(codes))

    def selected_class(self) -> str | None:
        return self._state.get(self.CLASS_KEY)

    def handle_select(self, code: str) -> None:
        code = code.strip()
        if code:
            self._state[self.CLASS_KEY] = self._service.normalize_class_code(code)
        else:
            self._state.pop(self.CLASS_KEY, None)

    # ---------- methoden en strategieën (voor keuzelijsten) ----------
    def families(self) -> tuple[MethodNode, ...]:
        return self._service.catalog().families()

    def family_names(self) -> list[str]:
        return [family.name for family in self.families()]

    def method_name(self, node_id: str) -> str:
        return self._service.catalog().get(node_id).name

    def method_ids(self) -> list[str]:
        return [m.id for m in self._service.catalog().methods()]

    def strategies(self) -> dict[str, str]:
        return self._service.strategies()

    # ---------- live overzicht ----------
    def overview(self) -> list[StudentProgress]:
        code = self.selected_class()
        return [] if code is None else self._service.class_overview(code)

    def integral_latex(self, question_id: str | None) -> str | None:
        question = self._service.question(question_id) if question_id else None
        return question.integral.latex() if question else None

    def handle_clear(self) -> None:
        if (code := self.selected_class()) is not None:
            self._service.clear_class(code)

    # ---------- quiz voor deze klas ----------
    def quiz(self) -> Quiz | None:
        code = self.selected_class()
        return None if code is None else self._service.quiz(code)

    def quiz_or_new(self) -> Quiz:
        """De bewaarde quiz, of een nieuwe met standaardinstellingen."""
        return self.quiz() or Quiz(self.selected_class() or "?")

    def pool(self, quiz: Quiz, include_excluded: bool = False) -> list[Question]:
        return self._service.quiz_pool(quiz, include_excluded)

    def level_counts(self, questions: list[Question]) -> dict[int, int]:
        return self._service.level_counts(questions)

    def question(self, question_id: str) -> Question | None:
        return self._service.question(question_id)

    def handle_save_quiz(self, quiz: Quiz) -> bool:
        try:
            saved = self._service.save_quiz(quiz)
        except ValueError as error:
            self._message("error", str(error))
            return False
        state = "open" if saved.is_open else "gesloten"
        self._message("success", f"Quiz voor {saved.code} bewaard ({state}).")
        return True

    def other_quizzes(self) -> list[Quiz]:
        """Quizzen van andere klassen, om instellingen van over te nemen."""
        return [q for q in self._service.quizzes() if q.code != self.selected_class()]

    def handle_copy_quiz(self, from_code: str) -> bool:
        code = self.selected_class()
        if code is None:
            return False
        try:
            self._service.copy_quiz(from_code, code)
        except ValueError as error:
            self._message("error", str(error))
            return False
        self._message("success", f"Instellingen van {from_code} overgenomen voor {code}.")
        return True

    def handle_delete_quiz(self) -> None:
        if (code := self.selected_class()) is not None:
            self._service.delete_quiz(code)
            self._message("info", f"Quiz verwijderd: met {code} oefenen leerlingen weer vrij.")

    # ---------- eigen vragen ----------
    def own_questions(self) -> tuple[Question, ...]:
        return self._service.own_questions()

    def check_own_question(self, draft: OwnQuestionDraft) -> str | None:
        """None als de vraag in orde is, anders de foutmelding."""
        try:
            self._service.preview_own_question(draft)
        except ValueError as error:
            return str(error)
        return None

    def handle_add_own_question(self, draft: OwnQuestionDraft) -> bool:
        try:
            question = self._service.add_own_question(draft)
        except (ValueError, RuntimeError) as error:
            self._message("error", str(error))
            return False
        self._message("success", f"Vraag {question.id} toegevoegd. Ze doet meteen mee in "
                                 "quizzen waarvan de filters ze toelaten.")
        return True

    def export_own_questions(self) -> str:
        return self._service.export_own_questions()

    def handle_import_own_questions(self, text: str) -> None:
        try:
            report = self._service.import_own_questions(text)
        except (ValueError, RuntimeError) as error:
            self._message("error", str(error))
            return
        parts = [f"{len(report.added)} vragen toegevoegd"]
        if report.skipped:
            parts.append(f"{len(report.skipped)} stonden er al")
        if report.errors:
            parts.append(f"{len(report.errors)} met een fout: " + "; ".join(report.errors[:3]))
        self._message("error" if report.errors and not report.added else "success",
                      ", ".join(parts) + ".")

    def handle_delete_own_question(self, question_id: str) -> None:
        self._service.delete_own_question(question_id)
        self._message("info", f"Vraag {question_id} verwijderd.")

    # ---------- meldingen ----------
    def pop_message(self) -> tuple[str, str] | None:
        return self._state.pop(self.MESSAGE_KEY, None)

    def _message(self, kind: str, text: str) -> None:
        self._state[self.MESSAGE_KEY] = (kind, text)
