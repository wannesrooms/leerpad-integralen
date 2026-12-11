"""Abstracte basisklasse voor één stap in een vraag."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence
from typing import Any

from model.questions.values import Evaluation, Hint, Mistake, Response, Verdict
from model.questions.visitor import StepVisitor


class Step(ABC):
    """Eén stap: een opdracht die de leerling beantwoordt en die zichzelf beoordeelt.

    Contract voor ELKE subklasse (Liskov / type conformity):
    - grade() geeft altijd een Evaluation met 0 <= score <= 1;
    - een fout of onleesbaar antwoord geeft een Evaluation met WRONG, nooit een exception.
    """

    def __init__(self, prompt_latex: str, hints: Sequence[Hint] = ()) -> None:
        self._prompt_latex = prompt_latex
        self._hints = tuple(hints)

    @property
    def prompt_latex(self) -> str:
        return self._prompt_latex

    def hint(self, n: int) -> Hint | None:
        """De n-de hint (vanaf 0), of None als er niet zoveel zijn."""
        return self._hints[n] if 0 <= n < len(self._hints) else None

    def hint_count(self) -> int:
        return len(self._hints)

    @property
    def asks_final_answer(self) -> bool:
        """Vraagt deze stap de uitkomst (primitieve, waarde) in plaats van een aanpak?

        Standaard niet; ExpressionStep overschrijft dit. Zo kan 'enkel methodes oefenen'
        die stappen weglaten zonder isinstance-tests (polymorfisme).
        """
        return False

    @abstractmethod
    def solution_text(self) -> str:
        """Het juiste antwoord, om te tonen na een fout (Markdown, LaTeX tussen $...$)."""

    @abstractmethod
    def grade(self, response: Response) -> Evaluation:
        """Beoordeelt het antwoord van de leerling."""

    @abstractmethod
    def accept(self, visitor: StepVisitor) -> Any:
        """Roept de juiste visit_...-methode van de visitor op."""

    # --- hergebruik voor subklassen (protected, zoals in hoofdstuk 7) ---
    def _apply_hint_penalty(self, raw_score: float, hints_used: int) -> float:
        penalty = sum(h.penalty for h in self._hints[:hints_used])
        return max(0.0, raw_score - penalty) if raw_score > 0 else 0.0

    def _evaluation(
            self,
            raw_score: float,
            response: Response,
            feedback: str = "",
            mistake: Mistake | None = None,
    ) -> Evaluation:
        """Maakt de Evaluation: score na hintaftrek, oordeel vóór hintaftrek."""
        return Evaluation(
            score=self._apply_hint_penalty(raw_score, response.hints_used),
            verdict=Verdict.from_score(raw_score),
            feedback=feedback,
            mistake=mistake,
        )
