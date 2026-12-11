"""Klasoverzicht voor de leraar, berekend uit de bewaarde pogingen.

Het niveau en de beheersing worden NIET apart bewaard: we spelen de pogingen van
elke leerling opnieuw af in een vers StudentProfile. Zo gelden voor de leraar
exact dezelfde regels als voor de leerling (één plek voor die logica).
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum

from model.learner import Attempt, StudentProfile
from model.methods import MethodCatalog


class Status(Enum):
    ACTIVE = "bezig"
    IDLE = "even stil"
    AWAY = "weg"


@dataclass(frozen=True)
class StudentProgress:
    """Eén rij in het klasoverzicht."""

    student: str
    status: Status
    level: int
    steps_answered: int
    recent_score: float | None  # gemiddelde van de laatste RECENT stappen
    last_active: datetime
    last_question_id: str | None
    needs_help: bool  # de laatste HELP_AFTER stappen waren allemaal fout
    family_mastery: dict[str, float | None] = field(default_factory=dict)  # familienaam -> 0..1
    weak_methods: tuple[str, ...] = ()  # namen van methoden


class ClassOverview:
    RECENT = 10
    HELP_AFTER = 3
    ACTIVE_WITHIN = timedelta(minutes=2)
    IDLE_WITHIN = timedelta(minutes=10)

    def __init__(self, catalog: MethodCatalog) -> None:
        self._catalog = catalog

    def build(self, attempts: Iterable[Attempt], students: Mapping[str, datetime],
              now: datetime | None = None) -> list[StudentProgress]:
        """Eén StudentProgress per leerling; wie hulp nodig heeft eerst, dan alfabetisch."""
        now = now or datetime.now()
        per_student: dict[str, list[Attempt]] = defaultdict(list)
        for attempt in attempts:
            per_student[attempt.student].append(attempt)
        names = set(per_student) | set(students)
        rows = [self._progress(name, per_student.get(name, []), students.get(name), now)
                for name in names]
        return sorted(rows, key=lambda r: (not r.needs_help, r.student.lower()))

    # ---------- privé ----------
    def _progress(self, name: str, attempts: list[Attempt], started: datetime | None,
                  now: datetime) -> StudentProgress:
        profile = StudentProfile(name)
        for attempt in sorted(attempts, key=lambda a: a.timestamp):
            profile.on_attempt(attempt)  # opnieuw afspelen = zelfde regels als de leerling

        moments = [a.timestamp for a in attempts] + ([started] if started else [])
        last_active = max(moments) if moments else now
        recent = [a.evaluation.score for a in attempts[-self.RECENT:]]
        last_few = attempts[-self.HELP_AFTER:]
        return StudentProgress(
            student=name,
            status=self._status(now - last_active),
            level=profile.level,
            steps_answered=len(attempts),
            recent_score=sum(recent) / len(recent) if recent else None,
            last_active=last_active,
            last_question_id=attempts[-1].question_id if attempts else None,
            needs_help=len(last_few) == self.HELP_AFTER
                       and all(a.evaluation.score < StudentProfile.BAD for a in last_few),
            family_mastery={f.name: profile.mastery(f) for f in self._catalog.families()},
            weak_methods=tuple(self._catalog.get(m).name for m in profile.weakest_methods()),
        )

    def _status(self, silence: timedelta) -> Status:
        if silence <= self.ACTIVE_WITHIN:
            return Status.ACTIVE
        if silence <= self.IDLE_WITHIN:
            return Status.IDLE
        return Status.AWAY
