"""Uitleg bij de methoden voor de hulppagina: formules en uitgewerkte voorbeelden.

Apart van Method (single responsibility): de catalogus zegt WELKE methoden er zijn en
wanneer je ze gebruikt, de gids legt uit HOE, met eigen voorbeelden in tussenstappen.
De voorbeelden staan in data/method_help.json en zijn bewust NIET uit de vragenbank
gehaald (tests/test_method_guide.py kijkt dat na, en ook dat elke uitkomst klopt).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class Formula:
    """Een formule om te onthouden, bv. 'sin²x in t' met de LaTeX erbij."""
    label: str
    latex: str


@dataclass(frozen=True)
class WorkedStep:
    """Eén tussenstap: wat je doet (tekst) en wat er dan staat (LaTeX, mag leeg zijn)."""
    text: str
    latex: str = ""


@dataclass(frozen=True)
class WorkedExample:
    """Een uitgewerkt voorbeeld. integrand en primitive (gewone tekst) dienen enkel om
    in de tests na te rekenen dat de uitkomst klopt; de leerling ziet de LaTeX."""
    title: str
    integral_latex: str
    steps: tuple[WorkedStep, ...]
    result_latex: str
    integrand: str
    primitive: str


@dataclass(frozen=True)
class MethodGuide:
    method_id: str
    tip: str = ""
    formulas: tuple[Formula, ...] = ()
    formulas_title: str = ""
    examples: tuple[WorkedExample, ...] = ()


@dataclass(frozen=True)
class Comparison:
    """Twee (of meer) methoden die je makkelijk verwart, naast elkaar gezet."""
    title: str
    family_id: str
    method_ids: tuple[str, ...]
    rows: tuple[tuple[str, ...], ...]  # eerste rij = kop
    note: str = ""


class MethodGuideBook:
    """Alle uitleg samen; vraag per methode de gids op."""

    def __init__(self, guides: dict[str, MethodGuide], comparisons: tuple[Comparison, ...] = ()) -> None:
        self._guides = dict(guides)
        self._comparisons = tuple(comparisons)

    def guide(self, method_id: str) -> MethodGuide | None:
        return self._guides.get(method_id)

    def method_ids(self) -> list[str]:
        return list(self._guides)

    def comparisons(self, family_id: str | None = None) -> list[Comparison]:
        return [c for c in self._comparisons if family_id is None or c.family_id == family_id]

    def examples(self) -> list[tuple[str, WorkedExample]]:
        return [(mid, ex) for mid, guide in self._guides.items() for ex in guide.examples]

    # ---------- inlezen ----------
    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> MethodGuideBook:
        guides = {}
        for method_id, raw in data.get("methods", {}).items():
            guides[method_id] = MethodGuide(
                method_id,
                tip=raw.get("tip", ""),
                formulas=tuple(Formula(f["label"], f["latex"]) for f in raw.get("formulas", ())),
                formulas_title=raw.get("formulas_title", ""),
                examples=tuple(_example(e) for e in raw.get("examples", ())),
            )
        comparisons = tuple(
            Comparison(c["title"], c["family"], tuple(c["methods"]),
                       tuple(tuple(row) for row in c["rows"]), c.get("note", ""))
            for c in data.get("comparisons", ()))
        return cls(guides, comparisons)

    @classmethod
    def load(cls, path: str | Path) -> MethodGuideBook:
        with open(path, encoding="utf-8") as handle:
            return cls.from_dict(json.load(handle))


def _example(raw: dict[str, Any]) -> WorkedExample:
    return WorkedExample(
        raw.get("title", ""),
        raw["integral"],
        tuple(WorkedStep(s.get("text", ""), s.get("latex", "")) for s in raw["steps"]),
        raw["result"],
        raw["check"]["f"],
        raw["check"]["F"],
    )
