"""Facade: de enige ingang van de controllers naar het model.

Leerlingkant: oefenen, met of zonder klascode. Lerarenkant (stap 6): een quiz
klaarzetten per klascode (filters op geziene methoden, focus, niveau, ...),
eigen vragen toevoegen, en het live klasoverzicht.
"""

from __future__ import annotations

import json
import threading
from dataclasses import dataclass, field
from collections import Counter
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path

from importing import BuildContext, JsonImporter, QuestionImportError
from model.classroom import ClassOverview, StudentProgress
from model.engine import EndlessStrategy, QuizSession, StrategyDeps, StrategyFactory
from model.learner import AttemptRepository, InMemoryAttemptRepository, ResultRecorder, StudentProfile
from model.mathexpr import ExpressionError, SympyExpression, check_answer
from model.methods import MethodCatalog, load_catalog
from model.questions import ExpressionStep, OwnQuestionRepository, Question
from model.quiz import InMemoryQuizRepository, Quiz, QuizRepository
from service.own_questions import OwnQuestionDraft, next_own_id
from storage.json_question_store import JsonQuestionStore

EXPORT_FORMAT = "leerpad-eigen-vragen"

PRACTICE = "oefenen"  # quizcode als de leerling geen klascode invult (wordt niet bewaard)
OWN_QUESTIONS = "eigen_vragen.json"


@dataclass
class ImportReport:
    """Wat er gebeurde bij het terugzetten van eigen vragen."""

    added: list[str] = field(default_factory=list)     # nieuwe id's
    skipped: list[str] = field(default_factory=list)   # integralen die er al waren
    errors: list[str] = field(default_factory=list)    # foutmeldingen


def _same(integral: str) -> str:
    """Integralen vergelijken zonder op spaties te letten."""
    return "".join(integral.split())


class QuizService:
    def __init__(self, catalog: MethodCatalog, questions: Sequence[Question],
                 repository: AttemptRepository | None = None,
                 quizzes: QuizRepository | None = None,
                 own_store: OwnQuestionRepository | None = None) -> None:
        self._catalog = catalog
        self._bank = tuple(questions)  # de vragenbank (data/questions.json), verandert niet
        self._repository = repository or InMemoryAttemptRepository()
        self._quizzes = quizzes or InMemoryQuizRepository()
        self._own_store = own_store  # None = geen eigen vragen (bv. in tests)
        self._importer = JsonImporter(BuildContext(catalog, SympyExpression.from_latex))
        self._lock = threading.Lock()
        self._own_version: int | None = None
        self._own: tuple[Question, ...] = ()
        self._rebuild_pools()

    @classmethod
    def from_data_folder(cls, folder: str | Path,
                         repository: AttemptRepository | None = None,
                         quizzes: QuizRepository | None = None,
                         own_store: OwnQuestionRepository | None = None) -> QuizService:
        """Bouwt alles op uit data/methods.json en data/questions.json.

        Eigen vragen: own_store (online: een tabel in Postgres), anders data/eigen_vragen.json.
        """
        folder = Path(folder)
        catalog = load_catalog(folder / "methods.json")
        context = BuildContext(catalog, SympyExpression.from_latex)
        questions = JsonImporter(context).load(folder / "questions.json")
        if own_store is None:
            own_store = JsonQuestionStore(folder / OWN_QUESTIONS)
        return cls(catalog, questions, repository, quizzes, own_store)

    # ---------- vragen en methoden ----------
    def catalog(self) -> MethodCatalog:
        return self._catalog

    def question_count(self, methods_only: bool = False) -> int:
        return len(self._pool(methods_only))

    def question(self, question_id: str) -> Question | None:
        self._sync_own()
        return self._by_id.get(question_id)

    @staticmethod
    def strategies() -> dict[str, str]:
        """{interne naam: label} voor een keuzelijst; de eerste is de standaard."""
        return {name: StrategyFactory.label(name) for name in StrategyFactory.names()}

    # ---------- leerlingkant ----------
    @staticmethod
    def new_profile(student: str) -> StudentProfile:
        if not student.strip():
            raise ValueError("Vul je naam in.")
        return StudentProfile(student.strip())

    @staticmethod
    def normalize_class_code(code: str) -> str:
        """' 5a-wis ' wordt '5A-WIS'; leeg wordt de oefenmodus."""
        return code.strip().upper() or PRACTICE

    def start_practice(self, profile: StudentProfile, strategy: str = "adaptief",
                       length: int | None = 5, methods_only: bool = False,
                       class_code: str = "") -> QuizSession:
        """Start een oefensessie.

        length None = oneindig: eerst alle vragen, daarna komen ze terug in willekeurige
        volgorde, maar nooit een vraag die zeer recent gesteld is (EndlessStrategy).
        Met een klascode wordt elke poging bewaard voor het klasoverzicht van de leraar.
        """
        code = self.normalize_class_code(class_code)
        pool = self._pool(methods_only)
        quiz = self.quiz(code) if code != PRACTICE else None
        if quiz is not None:  # de leraar zette een quiz klaar: die instellingen gelden
            if not quiz.is_open:
                raise ValueError(f"De quiz met klascode {code} is gesloten. Vraag het aan je leraar.")
            pool = self.quiz_pool(quiz)
            strategy, length = quiz.strategy, quiz.length
            if not pool:
                raise ValueError(f"De quiz met klascode {code} heeft (nog) geen vragen.")
        selection = StrategyFactory.create(strategy, StrategyDeps(profile=profile))
        if length is None:
            selection = EndlessStrategy(selection)  # Decorator rond de gekozen strategie
        session = QuizSession(
            student=profile.student,
            pool=pool,
            strategy=selection,
            length=length,
            quiz_code=code,
        )
        session.add_observer(profile)
        if code != PRACTICE:
            session.add_observer(ResultRecorder(self._repository))
            self._repository.register_student(code, profile.student, datetime.now())
        return session

    # ---------- lerarenkant ----------
    def class_codes(self) -> list[str]:
        return self._repository.class_codes()

    def class_overview(self, class_code: str, now: datetime | None = None) -> list[StudentProgress]:
        code = self.normalize_class_code(class_code)
        return ClassOverview(self._catalog).build(
            self._repository.attempts(code), self._repository.students(code), now)

    def clear_class(self, class_code: str) -> None:
        self._repository.clear(self.normalize_class_code(class_code))

    # ---------- lerarenkant: quizzen ----------
    def quiz(self, class_code: str) -> Quiz | None:
        return self._quizzes.by_code(self.normalize_class_code(class_code))

    def quizzes(self) -> list[Quiz]:
        return self._quizzes.all()

    def save_quiz(self, quiz: Quiz) -> Quiz:
        """Bewaart de quiz (onder de genormaliseerde klascode) en geeft hem terug."""
        code = self.normalize_class_code(quiz.code)
        if code == PRACTICE.upper() or code == PRACTICE:
            raise ValueError("Kies een klascode, bv. 6WEA.")
        for method_id in (*(quiz.seen_methods or ()), *quiz.focus_methods):
            if method_id not in self._catalog:
                raise ValueError(f"Onbekende methode '{method_id}'.")
        quiz = quiz.with_changes(code=code)
        self._quizzes.save(quiz)
        return quiz

    def copy_quiz(self, from_code: str, to_code: str) -> Quiz:
        """Neemt de instellingen van een andere klas over (bv. dezelfde toets voor 6WEB)."""
        source = self.quiz(from_code)
        if source is None:
            raise ValueError(f"Geen quiz met klascode {from_code}.")
        return self.save_quiz(source.with_changes(code=to_code))

    def delete_quiz(self, class_code: str) -> None:
        self._quizzes.delete(self.normalize_class_code(class_code))

    def quiz_pool(self, quiz: Quiz, include_excluded: bool = False) -> list[Question]:
        """De vragen die in deze quiz kunnen komen (de filter van de quiz op de vragenbank).

        include_excluded=True: ook de vragen die de leraar met de hand wegvinkte
        (om ze in het lerarenscherm terug te kunnen aanvinken).
        """
        if include_excluded:
            quiz = quiz.with_changes(excluded=())
        return quiz.build_filter(self._catalog).apply(self._pool(quiz.methods_only))

    def level_counts(self, questions: Sequence[Question]) -> dict[int, int]:
        """{niveau: aantal vragen}, voor de voorvertoning van de leraar."""
        counts = Counter(q.difficulty for q in questions)
        return {level: counts.get(level, 0) for level in range(1, 6)}

    # ---------- lerarenkant: eigen vragen ----------
    def own_questions(self) -> tuple[Question, ...]:
        self._sync_own()
        return self._own

    def preview_own_question(self, draft: OwnQuestionDraft) -> Question:
        """Bouwt en controleert de vraag zonder ze te bewaren. ValueError bij een fout."""
        return self._validate_record(draft.to_record(next_own_id(set(self._by_id))))

    def _validate_record(self, record: dict) -> Question:
        """Leest één record in en kijkt elke primitieve na. ValueError bij een fout."""
        try:
            question = self._importer.parse_record(record)
        except QuestionImportError as error:
            raise ValueError(f"Deze vraag kan ik niet inlezen: {error}") from error
        for step in question.steps():
            if isinstance(step, ExpressionStep):
                try:
                    correct = check_answer(question.integral, step.expected)
                except (ExpressionError, TypeError, ValueError):
                    correct = False
                if not correct:
                    raise ValueError("De primitieve klopt niet: haar afgeleide is niet de integrand.")
        return question

    def add_own_question(self, draft: OwnQuestionDraft) -> Question:
        """Controleert de vraag en bewaart ze (lokaal data/eigen_vragen.json, online Postgres)."""
        if self._own_store is None:
            raise RuntimeError("Eigen vragen bewaren kan hier niet (geen bestand ingesteld).")
        question = self.preview_own_question(draft)
        self._own_store.add(draft.to_record(question.id))
        self._sync_own()
        return question

    def export_own_questions(self) -> str:
        """Alle eigen vragen als tekst (JSON), om te bewaren of naar een collega te sturen."""
        records = self._own_store.records() if self._own_store is not None else []
        return json.dumps({"formaat": EXPORT_FORMAT, "questions": records},
                          ensure_ascii=False, indent=2) + "\n"

    def import_own_questions(self, text: str) -> ImportReport:
        """Zet geëxporteerde eigen vragen terug. Vragen die er al zijn, worden overgeslagen.

        'Er al zijn' = dezelfde integraal (spaties tellen niet) als een bestaande eigen vraag.
        Bezette id's krijgen een nieuwe eigen-id. Een foute vraag stopt de rest niet.
        """
        if self._own_store is None:
            raise RuntimeError("Eigen vragen bewaren kan hier niet (geen bestand ingesteld).")
        try:
            records = json.loads(text).get("questions", [])
        except (json.JSONDecodeError, AttributeError) as error:
            raise ValueError("Dit is geen geldige export van eigen vragen.") from error
        report = ImportReport()
        known = {_same(r.get("integral", "")) for r in self._own_store.records()}
        for number, record in enumerate(records, start=1):
            label = record.get("integral", f"vraag {number}") if isinstance(record, dict) else f"vraag {number}"
            if not isinstance(record, dict):
                report.errors.append(f"{label}: geen vraag")
                continue
            if _same(record.get("integral", "")) in known:
                report.skipped.append(label)
                continue
            record = dict(record)
            self._sync_own()
            if record.get("id") in self._by_id or not record.get("id"):
                record["id"] = next_own_id(set(self._by_id))
            record.setdefault("status", "goedgekeurd")
            try:
                self._validate_record(record)
            except ValueError as error:
                report.errors.append(f"{label}: {error}")
                continue
            self._own_store.add(record)
            known.add(_same(record["integral"]))
            self._sync_own()
            report.added.append(record["id"])
        return report

    def delete_own_question(self, question_id: str) -> None:
        if self._own_store is not None:
            self._own_store.delete(question_id)
            self._sync_own()

    # ---------- privé ----------
    def _pool(self, methods_only: bool) -> tuple[Question, ...]:
        self._sync_own()
        return self._method_questions if methods_only else self._questions

    def _sync_own(self) -> None:
        """Leest de eigen vragen opnieuw in als ze veranderd zijn (bestand of databank).

        Zo ziet app.py (een ander programma dan leraar.py) een nieuwe eigen vraag
        zonder herstart. Een kapotte eigen vraag wordt overgeslagen, niet de hele site.
        """
        if self._own_store is None:
            return
        version = self._own_store.version()
        if version == self._own_version:
            return
        with self._lock:
            if version == self._own_version:
                return
            bank_ids = {q.id for q in self._bank}
            own = []
            for record in self._own_store.records():
                try:
                    question = self._importer.parse_record(record)
                except QuestionImportError:
                    continue
                if question.id not in bank_ids:
                    own.append(question)
            self._own = tuple(own)
            self._own_version = version
            self._rebuild_pools()

    def _rebuild_pools(self) -> None:
        self._questions = self._bank + self._own
        # 'enkel methodes': dezelfde vragen zonder de stap 'geef een primitieve'
        self._method_questions = tuple(
            q for q in (question.without_final_answer() for question in self._questions) if q)
        self._by_id = {q.id: q for q in self._questions}

