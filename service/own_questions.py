"""Een eigen vraag van een leraar: van formulier naar JSON-record en terug.

Het lerarenscherm vult een OwnQuestionDraft in; to_record() maakt er een record van
in precies hetzelfde formaat als data/questions.json. De JsonImporter controleert het
daarna, net als elke andere vraag (één plek voor de regels).
from_record() doet het omgekeerde, om een bewaarde vraag in het formulier te bewerken.

Wie de vraag maakte en of ze goedgekeurd is (owner, author, status) vult de QuizService
in, niet het formulier: zo kan een leraar zichzelf niet goedkeuren.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

PREFIX = "eigen-"
SLOWER_QUALITY = 0.8  # standaardscore voor een methode die werkt maar trager is
SLOWER_FEEDBACK = "Dit werkt ook, maar er is een snellere methode."


@dataclass(frozen=True)
class OwnQuestionDraft:
    integrand: str                         # LaTeX van f(x), zonder \int en dx
    difficulty: int
    # aanvaarde methoden met hun score: ((methode-id, score), ...). 1.0 = volle punten,
    # 0.8 = werkt maar trager, ... Minstens één methode krijgt de volle punten (meer mag).
    scores: tuple[tuple[str, float], ...]
    # feedback voor de leerling bij een methode met een lagere score: ((methode-id, tekst), ...).
    # Leeg of ontbrekend = de standaardtekst SLOWER_FEEDBACK.
    feedback: tuple[tuple[str, str], ...] = ()
    method_hint: str = ""
    primitive: str = ""                    # LaTeX; leeg = enkel de methode vragen
    primitive_hint: str = ""
    extra_targets: tuple[str, ...] = field(default=())  # andere methoden die de vraag oefent

    def integral_latex(self) -> str:
        return rf"\int {self.integrand.strip()}\,dx"

    def to_record(self, question_id: str) -> dict[str, Any]:
        if not self.integrand.strip():
            raise ValueError("Vul de functie onder het integraalteken in.")
        self.check_scores()
        accepted = [{"method": m, "quality": round(q, 2)} | ({} if q == 1.0 else {"feedback": self.feedback_for(m)})
                    for m, q in self.ordered_scores()]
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
        best = self.full_score_methods()
        targets = best + [m for m in self.extra_targets if m not in best]
        return {
            "id": question_id,
            "integral": self.integral_latex(),
            "difficulty": self.difficulty,
            "skill": "full_solution" if self.primitive.strip() else "method_choice",
            "target_methods": targets,
            "steps": steps,
        }

    @classmethod
    def from_record(cls, record: dict[str, Any]) -> OwnQuestionDraft | None:
        """Het formulier terug invullen vanuit een bewaarde vraag.

        None als de vraag niet in het formulier past (bv. een meerkeuzestap uit een import):
        die kan je dan enkel goedkeuren, afwijzen of archiveren.
        """
        steps = record.get("steps", [])
        kinds = [step.get("kind") for step in steps]
        if kinds not in (["method"], ["method", "expression"]):
            return None
        integral = str(record.get("integral", "")).strip()
        if not (integral.startswith(r"\int") and integral.endswith(r"\,dx")):
            return None
        accepted = steps[0].get("accepted", [])
        if not accepted:
            return None
        scores = tuple((a["method"], float(a.get("quality", 1.0))) for a in accepted)
        feedback = tuple((a["method"], str(a["feedback"])) for a in accepted
                         if a.get("feedback") and a["feedback"] != SLOWER_FEEDBACK
                         and float(a.get("quality", 1.0)) < 1.0)
        best = {m for m, q in scores if q == 1.0}
        final = steps[1] if len(steps) == 2 else {}
        return cls(
            integrand=integral[len(r"\int"):-len(r"\,dx")].strip(),
            difficulty=int(record.get("difficulty", 2)),
            scores=scores,
            feedback=feedback,
            method_hint=_first_hint(steps[0]),
            primitive=str(final.get("expected", "")),
            primitive_hint=_first_hint(final),
            extra_targets=tuple(m for m in record.get("target_methods", []) if m not in best),
        )

    # ---------- scores ----------
    def ordered_scores(self) -> list[tuple[str, float]]:
        """Hoogste score eerst (de eerste met 1.0 noemt de app 'de snelste')."""
        return sorted(self.scores, key=lambda item: -item[1])

    def feedback_for(self, method_id: str) -> str:
        """De feedback bij deze methode (standaardtekst als de leraar niets invulde)."""
        return dict(self.feedback).get(method_id, "").strip() or SLOWER_FEEDBACK

    def full_score_methods(self) -> list[str]:
        return [m for m, q in self.ordered_scores() if q == 1.0]

    def check_scores(self) -> None:
        """ValueError als de scores niet kloppen (met een uitleg voor de leraar)."""
        if not self.scores:
            raise ValueError("Kies minstens één methode.")
        methods = [m for m, _ in self.scores]
        if len(set(methods)) != len(methods):
            raise ValueError("Elke methode mag maar één keer voorkomen.")
        if any(not 0 < q <= 1 for _, q in self.scores):
            raise ValueError("Een score ligt tussen 1% en 100%.")
        if not self.full_score_methods():
            raise ValueError("Minstens één methode moet de volle score (100%) krijgen.")


def _hints(text: str) -> list[dict[str, Any]]:
    return [{"text": text.strip(), "penalty": 0.2}] if text.strip() else []


def _first_hint(step: dict[str, Any]) -> str:
    hints = step.get("hints") or []
    return str(hints[0].get("text", "")) if hints else ""


def next_own_id(existing: set[str]) -> str:
    """eigen-001, eigen-002, ...: de eerste vrije."""
    number = 1
    while f"{PREFIX}{number:03d}" in existing:
        number += 1
    return f"{PREFIX}{number:03d}"
