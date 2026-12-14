"""Facade: de enige ingang van de controllers naar het model.

Leerlingkant: oefenen, met of zonder klascode. Lerarenkant (stap 6): een quiz
klaarzetten per klascode (filters op geziene methoden, focus, niveau, ...),
eigen vragen toevoegen, en het live klasoverzicht.
Leraaraccounts (stap 8): elke eigen vraag heeft een eigenaar en een status; een leraar
beheert enkel de eigen vragen, de beheerder controleert en mag alles.
"""

from __future__ import annotations

import copy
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
from model.accounts import Teacher
from model.questions import (
    ExpressionStep,
    OwnQuestion,
    OwnQuestionRepository,
    Question,
    ReviewStatus,
    migrate_record,
)
from model.quiz import InMemoryQuizRepository, Quiz, QuizRepository
from service.own_questions import OwnQuestionDraft, next_own_id
from service.review import AnswerCheck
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


def _correct(question: Question, step: ExpressionStep) -> bool:
    try:
        return check_answer(question.integral, step.expected)
    except (ExpressionError, TypeError, ValueError):
        return False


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
        self._own: tuple[Question, ...] = ()          # eigen vragen die in quizzen mogen
        self._own_all: tuple[OwnQuestion, ...] = ()   # alle eigen vragen, ook archief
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
        service = cls(catalog, questions, repository, quizzes, own_store)
        service.migrate_own_questions()  # oude eigen vragen: eigenaar, status, archief
        return service

    # ---------- vragen en methoden ----------
    def catalog(self) -> MethodCatalog:
        return self._catalog

    def question_count(self, methods_only: bool = False) -> int:
        return len(self._pool(methods_only))

    def question(self, question_id: str) -> Question | None:
        self._sync_own()
        return self._by_id.get(question_id)

    def method_examples(self, method_id: str, limit: int = 2) -> list[tuple[str, str]]:
        """Voorbeelden voor de hulppagina: (integraal, primitieve) uit de goedgekeurde vragenbank.

        Vragen waarin deze methode de (enige) doelmethode is, de makkelijkste eerst.
        """
        found = []
        for question in sorted(self._bank, key=lambda q: (q.difficulty, q.id)):
            if not question.approved or question.target_methods != frozenset({method_id}):
                continue
            final = next((s for s in question.steps() if isinstance(s, ExpressionStep)), None)
            if final is not None and final.up_to_constant:
                found.append((question.integral.latex(), final.expected.latex()))
            if len(found) == limit:
                break
        return found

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

    def clear_class(self, class_code: str, teacher: Teacher | None = None) -> None:
        self._require_class(class_code, teacher)
        self._repository.clear(self.normalize_class_code(class_code))

    # ---------- lerarenkant: quizzen ----------
    # Elke quiz heeft een eigenaar. teacher None = geen controle (scripts en tests).
    def quiz(self, class_code: str) -> Quiz | None:
        return self._quizzes.by_code(self.normalize_class_code(class_code))

    def quizzes(self, teacher: Teacher | None = None) -> list[Quiz]:
        """Alle quizzen, of enkel die van deze leraar (beheerder: alle)."""
        return [q for q in self._quizzes.all() if teacher is None or teacher.can_manage(q.owner)]

    def can_manage_class(self, class_code: str, teacher: Teacher) -> bool:
        """Mag deze leraar de quiz en het overzicht van deze klascode zien en wijzigen?

        Een klascode zonder quiz (vrij oefenen) is van niemand: iedereen mag erbij.
        """
        quiz = self.quiz(class_code)
        return quiz is None or teacher.can_manage(quiz.owner)

    def class_owner(self, class_code: str) -> str:
        quiz = self.quiz(class_code)
        return quiz.owner if quiz else ""

    def save_quiz(self, quiz: Quiz, teacher: Teacher | None = None) -> Quiz:
        """Bewaart de quiz (onder de genormaliseerde klascode) en geeft hem terug.

        Een nieuwe quiz wordt van de leraar die hem maakt; een bestaande blijft van haar
        eigenaar. Een klascode van een andere leraar: PermissionError.
        """
        code = self.normalize_class_code(quiz.code)
        if code == PRACTICE.upper() or code == PRACTICE:
            raise ValueError("Kies een klascode, bv. 6WEA.")
        for method_id in (*(quiz.seen_methods or ()), *quiz.focus_methods):
            if method_id not in self._catalog:
                raise ValueError(f"Onbekende methode '{method_id}'.")
        existing = self.quiz(code)
        owner = quiz.owner
        if teacher is not None:
            self._require_class(code, teacher)
            owner = existing.owner if existing else teacher.username
        quiz = quiz.with_changes(code=code, owner=owner)
        self._quizzes.save(quiz)
        return quiz

    def copy_quiz(self, from_code: str, to_code: str, teacher: Teacher | None = None) -> Quiz:
        """Neemt de instellingen van een andere klas over (bv. dezelfde toets voor 6WEB)."""
        source = self.quiz(from_code)
        if source is None or (teacher is not None and not teacher.can_manage(source.owner)):
            raise ValueError(f"Geen quiz met klascode {from_code}.")
        target = self.quiz(to_code)
        owner = target.owner if target else (teacher.username if teacher else source.owner)
        return self.save_quiz(source.with_changes(code=to_code, owner=owner), teacher)

    def delete_quiz(self, class_code: str, teacher: Teacher | None = None) -> None:
        self._require_class(class_code, teacher)
        self._quizzes.delete(self.normalize_class_code(class_code))

    def set_quiz_owner(self, class_code: str, owner: Teacher, teacher: Teacher) -> None:
        """De beheerder geeft een quiz (bv. een oude zonder eigenaar) aan een leraar."""
        self._require_admin(teacher)
        quiz = self.quiz(class_code)
        if quiz is None:
            raise ValueError(f"Geen quiz met klascode {class_code}.")
        self._quizzes.save(quiz.with_changes(owner=owner.username))

    def _require_class(self, class_code: str, teacher: Teacher | None) -> None:
        if teacher is not None and not self.can_manage_class(class_code, teacher):
            raise PermissionError(f"Klascode {self.normalize_class_code(class_code)} is in gebruik "
                                  "door een andere leraar. Kies een andere klascode.")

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
    # Elke methode krijgt de ingelogde leraar mee. De rechten worden HIER nagekeken,
    # niet enkel in het scherm: zo kan een gewone leraar nooit andermans vraag wijzigen.
    def own_questions(self, teacher: Teacher | None = None,
                      include_archived: bool = False) -> tuple[OwnQuestion, ...]:
        """Eigen vragen die deze leraar mag beheren (beheerder: alle). None: alle (scripts, tests)."""
        self._sync_own()
        return tuple(q for q in self._own_all
                     if (include_archived or not q.archived)
                     and (teacher is None or teacher.can_manage(q.owner)))

    def review_queue(self, teacher: Teacher) -> tuple[OwnQuestion, ...]:
        """Nieuwe of bewerkte vragen die de beheerder nog moet controleren."""
        self._require_admin(teacher)
        return tuple(q for q in self.own_questions(teacher) if q.status is ReviewStatus.PENDING)

    def archived_questions(self, teacher: Teacher) -> tuple[OwnQuestion, ...]:
        self._require_admin(teacher)
        return tuple(q for q in self.own_questions(teacher, include_archived=True) if q.archived)

    def own_question(self, question_id: str) -> OwnQuestion | None:
        self._sync_own()
        return next((q for q in self._own_all if q.id == question_id), None)

    def own_question_draft(self, question_id: str, teacher: Teacher) -> OwnQuestionDraft | None:
        """Het ingevulde formulier om deze vraag te bewerken (None: past niet in het formulier)."""
        return OwnQuestionDraft.from_record(self._record_to_manage(question_id, teacher))

    def preview_own_question(self, draft: OwnQuestionDraft) -> Question:
        """Bouwt en controleert de vraag zonder ze te bewaren. ValueError bij een fout."""
        return self._validate_record(draft.to_record(next_own_id(set(self._by_id) | self._own_ids())))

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

    def add_own_question(self, draft: OwnQuestionDraft, teacher: Teacher) -> Question:
        """Controleert de vraag en bewaart ze op naam van de leraar.

        Een gewone leraar: status 'te controleren' (de vraag doet wel al mee in quizzen
        zonder 'enkel goedgekeurde vragen'). De beheerder: meteen goedgekeurd.
        """
        store = self._store()
        question = self.preview_own_question(draft)
        record = draft.to_record(question.id)
        record.update(owner=teacher.username, author=teacher.name,
                      status=self._status_after_edit(teacher).value, archived=False)
        store.add(record)
        self._sync_own()
        return self._importer.parse_record(record)  # met auteur en status

    def update_own_question(self, question_id: str, draft: OwnQuestionDraft,
                            teacher: Teacher) -> Question:
        """Bewerkt een vraag. Na een bewerking door een gewone leraar moet de beheerder
        ze opnieuw controleren; eigenaar en auteur blijven dezelfde."""
        old = self._record_to_manage(question_id, teacher)
        record = draft.to_record(question_id)
        self._validate_record(record)
        for key in ("owner", "author", "archived"):
            record[key] = old.get(key, "" if key != "archived" else False)
        record["status"] = (old.get("status", ReviewStatus.PENDING.value) if teacher.is_admin
                            else ReviewStatus.PENDING.value)
        self._store().update(record)
        self._sync_own()
        return self._importer.parse_record(record)

    # ---------- ruwe records (het controlescherm, zoals beheer.py) ----------
    def own_record(self, question_id: str, teacher: Teacher) -> dict:
        """Een kopie van het JSON-record van een eigen vraag."""
        return copy.deepcopy(self._record_to_manage(question_id, teacher))

    def check_own_record(self, record: dict) -> list[AnswerCheck]:
        """Controleert elk verwacht antwoord. QuestionImportError als de vraag niet in te lezen is."""
        question = self._importer.parse_record(record)
        return [AnswerCheck(number, str(raw.get("expected", "")), _correct(question, step))
                for number, (step, raw) in enumerate(zip(question.steps(), record.get("steps", [])), start=1)
                if isinstance(step, ExpressionStep)]

    def replace_own_record(self, question_id: str, record: dict, teacher: Teacher) -> None:
        """De beheerder past een vraag aan als JSON. Eigenaar, status en archief blijven."""
        self._require_admin(teacher)
        old = self._record_to_manage(question_id, teacher)
        if record.get("id", question_id) != question_id:
            raise ValueError("De id van een eigen vraag kan niet veranderen.")
        new = {**copy.deepcopy(record), "id": question_id}
        for key in ("owner", "author", "status", "archived", "review_note"):
            if key in old:
                new[key] = old[key]
        self._validate_record(new)
        self._store().update(new)
        self._sync_own()

    def approve_own_question(self, question_id: str, teacher: Teacher) -> None:
        self._set_review(question_id, teacher, ReviewStatus.APPROVED, "")

    def reject_own_question(self, question_id: str, teacher: Teacher, note: str = "") -> None:
        """Afgewezen vragen komen in geen enkele quiz; de leraar ziet de uitleg en kan ze verbeteren."""
        self._set_review(question_id, teacher, ReviewStatus.REJECTED, note.strip())

    def archive_own_question(self, question_id: str, teacher: Teacher) -> None:
        """'Verwijderen' door een leraar: de vraag verdwijnt overal, maar blijft bewaard."""
        record = self._record_to_manage(question_id, teacher)
        self._store().update({**record, "archived": True})
        self._sync_own()

    def restore_own_question(self, question_id: str, teacher: Teacher) -> None:
        self._require_admin(teacher)
        record = self._record_to_manage(question_id, teacher)
        self._store().update({**record, "archived": False})
        self._sync_own()

    def purge_own_question(self, question_id: str, teacher: Teacher) -> None:
        """Definitief wissen: enkel de beheerder, en enkel uit het archief."""
        self._require_admin(teacher)
        record = self._record_to_manage(question_id, teacher)
        if not record.get("archived"):
            raise ValueError("Archiveer de vraag eerst; enkel gearchiveerde vragen kun je wissen.")
        self._store().delete(question_id)
        self._sync_own()

    def set_owner(self, question_id: str, owner: Teacher, teacher: Teacher) -> None:
        """De beheerder geeft een vraag (bv. een oude zonder eigenaar) aan een leraar."""
        self._require_admin(teacher)
        record = self._record_to_manage(question_id, teacher)
        self._store().update({**record, "owner": owner.username, "author": owner.name})
        self._sync_own()

    def migrate_own_questions(self) -> int:
        """Zet eigen vragen van vóór de leraaraccounts om (eigenaar, status, archief).

        Mag bij elke start lopen: vragen die al omgezet zijn, blijven ongemoeid.
        Geeft het aantal omgezette vragen terug.
        """
        if self._own_store is None:
            return 0
        count = 0
        for record in self._own_store.records():
            if (migrated := migrate_record(record)) is not None:
                self._own_store.update(migrated)
                count += 1
        if count:
            self._sync_own()
        return count

    def export_own_questions(self, teacher: Teacher | None = None) -> str:
        """De eigen vragen (van deze leraar; beheerder: alle) als tekst (JSON)."""
        visible = {q.id for q in self.own_questions(teacher)}
        records = [r for r in self._own_records() if r.get("id") in visible]
        return json.dumps({"formaat": EXPORT_FORMAT, "questions": records},
                          ensure_ascii=False, indent=2) + "\n"

    def import_own_questions(self, text: str, teacher: Teacher) -> ImportReport:
        """Zet geëxporteerde eigen vragen terug. Vragen die er al zijn, worden overgeslagen.

        'Er al zijn' = dezelfde integraal (spaties tellen niet) als een bestaande eigen vraag.
        Bezette id's krijgen een nieuwe eigen-id. Een foute vraag stopt de rest niet.
        Een gewone leraar wordt eigenaar en de vragen zijn 'te controleren'. De beheerder
        (een back-up terugzetten) behoudt eigenaar en status uit het bestand.
        """
        store = self._store()
        try:
            records = json.loads(text).get("questions", [])
        except (json.JSONDecodeError, AttributeError) as error:
            raise ValueError("Dit is geen geldige export van eigen vragen.") from error
        report = ImportReport()
        known = {_same(r.get("integral", "")) for r in store.records()}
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
            if record.get("id") in self._by_id or record.get("id") in self._own_ids() or not record.get("id"):
                record["id"] = next_own_id(set(self._by_id) | self._own_ids())
            if teacher.is_admin:
                record.setdefault("owner", teacher.username)
                record.setdefault("author", teacher.name)
                record["status"] = ReviewStatus.parse(record.get("status")).value
            else:
                record.update(owner=teacher.username, author=teacher.name,
                              status=ReviewStatus.PENDING.value)
                record.pop("review_note", None)
            record["archived"] = False
            try:
                self._validate_record(record)
            except ValueError as error:
                report.errors.append(f"{label}: {error}")
                continue
            store.add(record)
            known.add(_same(record["integral"]))
            self._sync_own()
            report.added.append(record["id"])
        return report

    def _store(self) -> OwnQuestionRepository:
        if self._own_store is None:
            raise RuntimeError("Eigen vragen bewaren kan hier niet (geen bestand ingesteld).")
        return self._own_store

    def _own_records(self) -> list[dict]:
        return self._own_store.records() if self._own_store is not None else []

    def _own_ids(self) -> set[str]:
        return {q.id for q in self._own_all}

    def _record_to_manage(self, question_id: str, teacher: Teacher) -> dict:
        """Het record van de vraag; PermissionError als deze leraar ze niet mag beheren."""
        record = next((r for r in self._own_records() if r.get("id") == question_id), None)
        if record is None:
            raise ValueError(f"Er is geen eigen vraag {question_id}.")
        if not teacher.can_manage(str(record.get("owner", ""))):
            raise PermissionError("Dit is niet jouw vraag: enkel de maker of de beheerder mag ze wijzigen.")
        return record

    @staticmethod
    def _require_admin(teacher: Teacher) -> None:
        if not teacher.is_admin:
            raise PermissionError("Enkel de beheerder mag dit.")

    @staticmethod
    def _status_after_edit(teacher: Teacher) -> ReviewStatus:
        return ReviewStatus.APPROVED if teacher.is_admin else ReviewStatus.PENDING

    def _set_review(self, question_id: str, teacher: Teacher, status: ReviewStatus, note: str) -> None:
        self._require_admin(teacher)
        record = self._record_to_manage(question_id, teacher)
        self._store().update({**record, "status": status.value, "review_note": note})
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
            all_own = []
            for record in self._own_store.records():
                try:
                    question = self._importer.parse_record(record)
                except QuestionImportError:
                    continue
                if question.id not in bank_ids:
                    all_own.append(OwnQuestion.from_record(question, record))
            self._own_all = tuple(all_own)
            # in de quizzen: niet afgewezen en niet gearchiveerd (de quiz kiest zelf of
            # 'te controleren' ook mag, met de optie 'enkel goedgekeurde vragen')
            own = [q.question for q in all_own if q.usable]
            self._own = tuple(own)
            self._own_version = version
            self._rebuild_pools()

    def _rebuild_pools(self) -> None:
        self._questions = self._bank + self._own
        # 'enkel methodes': dezelfde vragen zonder de stap 'geef een primitieve'
        self._method_questions = tuple(
            q for q in (question.without_final_answer() for question in self._questions) if q)
        self._by_id = {q.id: q for q in self._questions}

