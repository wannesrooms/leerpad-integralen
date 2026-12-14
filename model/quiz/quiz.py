"""Een quiz die de leraar klaarzet voor een klascode.

De quiz bevat zelf geen vragen: enkel de instellingen. De vragenpool wordt telkens
opnieuw opgehaald met build_filter(), zodat ook nieuwe (eigen) vragen meedoen.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, replace
from typing import Any

from model.methods import MethodCatalog
from model.quiz.filters import (
    AllOf,
    ApprovedFilter,
    DifficultyFilter,
    ExcludeFilter,
    FocusMethodsFilter,
    QuestionFilter,
    SeenMethodsFilter,
)


@dataclass(frozen=True)
class Quiz:
    """Invariant: 1 <= min_level <= max_level <= 5, length None of >= 1."""

    code: str                                   # = de klascode die leerlingen invullen
    title: str = ""
    is_open: bool = True                        # gesloten: leerlingen kunnen niet starten
    methods_only: bool = False                  # enkel de methodekeuze, geen primitieve
    length: int | None = 10                     # None = oneindig
    strategy: str = "adaptief"
    seen_methods: tuple[str, ...] | None = None  # None = alle methoden gezien
    focus_methods: tuple[str, ...] = ()         # leeg = geen focus
    min_level: int = 1
    max_level: int = 5
    approved_only: bool = False
    excluded: tuple[str, ...] = field(default=())  # vraag-id's die de leraar wegvinkte
    owner: str = ""                             # gebruikersnaam van de leraar ("" = enkel de beheerder)

    def __post_init__(self) -> None:
        if not self.code:
            raise ValueError("Een quiz heeft een klascode nodig.")
        if not 1 <= self.min_level <= self.max_level <= 5:
            raise ValueError("Niveaus moeten tussen 1 en 5 liggen, minimum <= maximum.")
        if self.length is not None and self.length < 1:
            raise ValueError("Een quiz heeft minstens één vraag.")

    def build_filter(self, catalog: MethodCatalog) -> QuestionFilter:
        """Zet de instellingen om naar één samengestelde filter (Composite)."""
        result = AllOf([DifficultyFilter(self.min_level, self.max_level)])
        if self.seen_methods is not None:
            result.add(SeenMethodsFilter(catalog.expand(self.seen_methods)))
        if self.focus_methods:
            result.add(FocusMethodsFilter(catalog.expand(self.focus_methods)))
        if self.approved_only:
            result.add(ApprovedFilter())
        if self.excluded:
            result.add(ExcludeFilter(self.excluded))
        return result

    def with_changes(self, **changes: Any) -> Quiz:
        return replace(self, **changes)

    # ---------- opslag (JSON in de database) ----------
    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Quiz:
        data = dict(data)
        for key in ("focus_methods", "excluded"):
            data[key] = tuple(data.get(key) or ())
        if data.get("seen_methods") is not None:
            data["seen_methods"] = tuple(data["seen_methods"])
        known = cls.__dataclass_fields__
        return cls(**{k: v for k, v in data.items() if k in known})
