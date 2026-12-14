"""Controller (MVC) voor het lerarenscherm: klas kiezen, quiz instellen, eigen vragen, overzicht."""

from __future__ import annotations

from collections.abc import MutableMapping
from typing import Any

from model.accounts import AccountError, Teacher, TeacherRecord
from model.classroom import StudentProgress
from model.methods import MethodNode
from model.questions import OwnQuestion, Question
from model.quiz import Quiz
from service import AccountService, QuizService
from service.own_questions import OwnQuestionDraft
from service.own_review import OwnQuestionReviewSource


class TeacherController:
    CLASS_KEY = "teacher_class_code"
    MESSAGE_KEY = "teacher_message"  # (soort, tekst) om na st.rerun() te tonen

    EDIT_KEY = "teacher_editing_question"  # id van de eigen vraag die in het formulier staat

    def __init__(self, service: QuizService, state: MutableMapping[str, Any],
                 teacher: Teacher | None = None, accounts: AccountService | None = None) -> None:
        self._service = service
        self._state = state
        self._teacher = teacher or Teacher.admin()
        self._accounts = accounts  # None: geen leraarlijst (bv. in tests)

    # ---------- wie is ingelogd ----------
    @property
    def teacher(self) -> Teacher:
        return self._teacher

    def is_admin(self) -> bool:
        return self._teacher.is_admin

    # ---------- klas ----------
    def class_codes(self) -> list[str]:
        """Klascodes met resultaten of met een quiz, zonder dubbels; enkel die van deze leraar."""
        codes = self._service.class_codes() + [q.code for q in self._service.quizzes(self._teacher)]
        return [c for c in dict.fromkeys(codes) if self._service.can_manage_class(c, self._teacher)]

    def can_manage_class(self) -> bool:
        """Mag deze leraar de gekozen klascode gebruiken (geen quiz van een andere leraar)?"""
        code = self.selected_class()
        return code is not None and self._service.can_manage_class(code, self._teacher)

    def class_owner_name(self) -> str:
        code = self.selected_class()
        return self.name_of(self._service.class_owner(code)) if code else ""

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
        return [] if code is None or not self.can_manage_class() else self._service.class_overview(code)

    def integral_latex(self, question_id: str | None) -> str | None:
        question = self._service.question(question_id) if question_id else None
        return question.integral.latex() if question else None

    def handle_clear(self) -> None:
        if (code := self.selected_class()) is not None:
            self._do(lambda: self._service.clear_class(code, self._teacher), f"Resultaten van {code} gewist.")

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
            saved = self._service.save_quiz(quiz, self._teacher)
        except (ValueError, PermissionError) as error:
            self._message("error", str(error))
            return False
        state = "open" if saved.is_open else "gesloten"
        self._message("success", f"Quiz voor {saved.code} bewaard ({state}).")
        return True

    def other_quizzes(self) -> list[Quiz]:
        """Quizzen van andere klassen, om instellingen van over te nemen."""
        return [q for q in self._service.quizzes(self._teacher) if q.code != self.selected_class()]

    def handle_copy_quiz(self, from_code: str) -> bool:
        code = self.selected_class()
        if code is None:
            return False
        try:
            self._service.copy_quiz(from_code, code, self._teacher)
        except (ValueError, PermissionError) as error:
            self._message("error", str(error))
            return False
        self._message("success", f"Instellingen van {from_code} overgenomen voor {code}.")
        return True

    def handle_delete_quiz(self) -> None:
        if (code := self.selected_class()) is not None:
            self._do(lambda: self._service.delete_quiz(code, self._teacher),
                     f"Quiz verwijderd: met {code} oefenen leerlingen weer vrij.")

    def handle_set_quiz_owner(self, username: str) -> None:
        code, owner = self.selected_class(), self._teacher_by_username(username)
        if code is None or owner is None:
            return
        self._do(lambda: self._service.set_quiz_owner(code, owner, self._teacher),
                 f"Quiz {code} hoort nu bij {owner.name}.")

    # ---------- leraren (beheerder) ----------
    def teacher_records(self) -> list[TeacherRecord]:
        return self._accounts.records() if self._accounts and self.is_admin() else []

    def handle_reset_pin(self, username: str, pin: str) -> bool:
        if self._accounts is None:
            return False
        try:
            self._accounts.reset_pin(username, pin, self._teacher)
        except (AccountError, PermissionError) as error:
            self._message("error", str(error))
            return False
        self._message("success", f"Nieuwe pincode ingesteld voor {self.name_of(username)}.")
        return True

    # ---------- eigen vragen ----------
    def own_questions(self) -> tuple[OwnQuestion, ...]:
        """Wat deze leraar mag beheren: de eigen vragen (beheerder: alle), zonder archief."""
        return self._service.own_questions(self._teacher)

    def my_questions(self) -> tuple[OwnQuestion, ...]:
        """Enkel de vragen die deze leraar zelf maakte (ook voor de beheerder)."""
        return tuple(q for q in self.own_questions() if q.owner == self._teacher.username)

    def review_source(self) -> OwnQuestionReviewSource:
        """De eigen vragen voor het controlescherm (zelfde scherm als beheer.py)."""
        return OwnQuestionReviewSource(self._service, self._teacher, owner_name=self.name_of)

    def review_queue(self) -> tuple[OwnQuestion, ...]:
        return self._service.review_queue(self._teacher) if self.is_admin() else ()

    def archived_questions(self) -> tuple[OwnQuestion, ...]:
        return self._service.archived_questions(self._teacher) if self.is_admin() else ()

    def owner_name(self, question: OwnQuestion) -> str:
        return self.name_of(question.owner, question.author)

    def name_of(self, username: str, fallback: str = "") -> str:
        if not username:
            return "geen eigenaar"
        if username == self._teacher.username:
            return self._teacher.name
        teacher = self._accounts.get(username) if self._accounts else None
        return teacher.name if teacher else (fallback or username)

    def teachers(self) -> list[Teacher]:
        """Alle geregistreerde leraren (om een vraag of quiz aan iemand toe te wijzen)."""
        return self._accounts.teachers() if self._accounts else []

    def _teacher_by_username(self, username: str) -> Teacher | None:
        owner = self._accounts.get(username) if self._accounts else None
        if owner is None:
            self._message("error", f"Onbekende leraar '{username}'.")
        return owner

    def check_own_question(self, draft: OwnQuestionDraft) -> str | None:
        """None als de vraag in orde is, anders de foutmelding."""
        try:
            self._service.preview_own_question(draft)
        except ValueError as error:
            return str(error)
        return None

    def handle_add_own_question(self, draft: OwnQuestionDraft) -> bool:
        try:
            question = self._service.add_own_question(draft, self._teacher)
        except (ValueError, RuntimeError, PermissionError) as error:
            self._message("error", str(error))
            return False
        if self.is_admin():
            self._message("success", f"Vraag {question.id} toegevoegd en goedgekeurd.")
        else:
            self._message("success", f"Vraag {question.id} toegevoegd. Ze doet meteen mee in quizzen "
                                     "waarvan de filters ze toelaten; quizzen met 'enkel goedgekeurde "
                                     "vragen' gebruiken ze pas na controle door de beheerder.")
        return True

    # bewerken: het formulier toont de vraag met deze id
    def editing(self) -> str | None:
        return self._state.get(self.EDIT_KEY)

    def edit_draft(self) -> OwnQuestionDraft | None:
        if (question_id := self.editing()) is None:
            return None
        try:
            return self._service.own_question_draft(question_id, self._teacher)
        except (ValueError, PermissionError):
            self.handle_stop_editing()
            return None

    def can_edit_in_form(self, question_id: str) -> bool:
        try:
            return self._service.own_question_draft(question_id, self._teacher) is not None
        except (ValueError, PermissionError):
            return False

    def handle_start_editing(self, question_id: str) -> None:
        self._state[self.EDIT_KEY] = question_id

    def handle_stop_editing(self) -> None:
        self._state.pop(self.EDIT_KEY, None)

    def handle_update_own_question(self, draft: OwnQuestionDraft) -> bool:
        if (question_id := self.editing()) is None:
            return False
        try:
            self._service.update_own_question(question_id, draft, self._teacher)
        except (ValueError, RuntimeError, PermissionError) as error:
            self._message("error", str(error))
            return False
        self.handle_stop_editing()
        extra = "" if self.is_admin() else " De beheerder controleert ze opnieuw."
        self._message("success", f"Vraag {question_id} bewaard.{extra}")
        return True

    # beheerder
    def handle_approve(self, question_id: str) -> None:
        self._do(lambda: self._service.approve_own_question(question_id, self._teacher),
                 f"Vraag {question_id} goedgekeurd.")

    def handle_reject(self, question_id: str, note: str) -> None:
        self._do(lambda: self._service.reject_own_question(question_id, self._teacher, note),
                 f"Vraag {question_id} afgewezen. Ze komt in geen enkele quiz.")

    def handle_archive(self, question_id: str) -> None:
        if self.editing() == question_id:
            self.handle_stop_editing()
        self._do(lambda: self._service.archive_own_question(question_id, self._teacher),
                 f"Vraag {question_id} verwijderd (gearchiveerd: de beheerder kan ze terugzetten).")

    def handle_restore(self, question_id: str) -> None:
        self._do(lambda: self._service.restore_own_question(question_id, self._teacher),
                 f"Vraag {question_id} teruggezet.")

    def handle_purge(self, question_id: str) -> None:
        self._do(lambda: self._service.purge_own_question(question_id, self._teacher),
                 f"Vraag {question_id} definitief gewist.")

    def handle_set_owner(self, question_id: str, username: str) -> None:
        if (owner := self._teacher_by_username(username)) is None:
            return
        self._do(lambda: self._service.set_owner(question_id, owner, self._teacher),
                 f"Vraag {question_id} hoort nu bij {owner.name}.")

    # bewaren en terugzetten
    def export_own_questions(self) -> str:
        return self._service.export_own_questions(self._teacher)

    def handle_import_own_questions(self, text: str) -> None:
        try:
            report = self._service.import_own_questions(text, self._teacher)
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

    def _do(self, action, success: str) -> bool:
        try:
            action()
        except (ValueError, RuntimeError, PermissionError) as error:
            self._message("error", str(error))
            return False
        self._message("success", success)
        return True

    # ---------- meldingen ----------
    def pop_message(self) -> tuple[str, str] | None:
        return self._state.pop(self.MESSAGE_KEY, None)

    def _message(self, kind: str, text: str) -> None:
        self._state[self.MESSAGE_KEY] = (kind, text)
