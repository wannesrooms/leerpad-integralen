"""Een eigen vraag van een leraar: van formulier naar JSON-record.

Het lerarenscherm vult een OwnQuestionDraft in; to_record() maakt er een record van
in precies hetzelfde formaat als data/questions.json. De JsonImporter controleert het
daarna, net als elke andere vraag (één plek voor de regels).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

PREFIX = "eigen-"
SLOWER_QUALITY = 0.8  # score voor een methode die werkt maar trager is


@dataclass(frozen=True)
class OwnQuestionDraft:
    integrand: str                         # LaTeX van f(x), zonder \int en dx
    difficulty: int
    best_method: str                       # methode-id
    slower_methods: tuple[str, ...] = ()   # werken ook, maar trager (gedeeltelijke score)
    method_hint: str = ""
    primitive: str = ""                    # LaTeX; leeg = enkel de methode vragen
    primitive_hint: str = ""
    author: str = "leraar"
    extra_targets: tuple[str, ...] = field(default=())  # andere methoden die de vraag oefent

    def integral_latex(self) -> str:
        return rf"\int {self.integrand.strip()}\,dx"

    def to_record(self, question_id: str) -> dict[str, Any]:
        if not self.integrand.strip():
            raise ValueError("Vul de functie onder het integraalteken in.")
        accepted = [{"method": self.best_method, "quality": 1.0}]
        accepted += [{"method": m, "quality": SLOWER_QUALITY,
                      "feedback": "Dit werkt ook, maar er is een snellere methode."}
                     for m in self.slower_methods if m != self.best_method]
        steps: list[dict[str, Any]] = [{
            "kind": "method",
            "prompt": "Welke methode is hier het meest geschikt?",
            "accepted": accepted,
            "hints": _hints(self.method_hint),
        }]
        if self.primitive.strip():
            steps.append({
                "kind": "expression",
                "prompt": "Geef een primitieve.",
                "expected": self.primitive.strip(),
                "hints": _hints(self.primitive_hint),
            })
        targets = [self.best_method] + [m for m in self.extra_targets if m != self.best_method]
        return {
            "id": question_id,
            "integral": self.integral_latex(),
            "difficulty": self.difficulty,
            "skill": "full_solution" if self.primitive.strip() else "method_choice",
            "target_methods": targets,
            "author": self.author.strip() or "leraar",
            "status": "goedgekeurd",  # de leraar schreef ze zelf: meteen bruikbaar
            "steps": steps,
        }


def _hints(text: str) -> list[dict[str, Any]]:
    return [{"text": text.strip(), "penalty": 0.2}] if text.strip() else []


def next_own_id(existing: set[str]) -> str:
    """eigen-001, eigen-002, ...: de eerste vrije."""
    number = 1
    while f"{PREFIX}{number:03d}" in existing:
        number += 1
    return f"{PREFIX}{number:03d}"
