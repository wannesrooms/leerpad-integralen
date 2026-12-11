"""De drie concrete soorten stappen."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from model.mathexpr import ExpressionError, MathExpression
from model.methods import MethodCatalog, MethodFamily
from model.questions.step import Step
from model.questions.values import (
    AcceptedMethod,
    Evaluation,
    Hint,
    Mistake,
    MistakeKind,
    Option,
    Response,
)
from model.questions.visitor import StepVisitor


class MultipleChoiceStep(Step):
    """Kies één optie. Elke optie heeft een eigen score, dus 'juist maar trager' kan ook hier."""

    def __init__(
            self,
            prompt_latex: str,
            options: Sequence[Option],
            hints: Sequence[Hint] = (),
            shuffle: bool = True,
    ) -> None:
        super().__init__(prompt_latex, hints)
        if len(options) < 2:
            raise ValueError("Een meerkeuzestap heeft minstens twee opties nodig.")
        if not any(o.score == 1.0 for o in options):
            raise ValueError("Minstens één optie moet volledig juist zijn (score 1.0).")
        self._options = tuple(options)
        self._shuffle = shuffle

    @property
    def options(self) -> tuple[Option, ...]:
        return self._options

    @property
    def shuffle(self) -> bool:
        return self._shuffle

    def solution_text(self) -> str:
        return next(o.label_latex for o in self._options if o.score == 1.0)

    def grade(self, response: Response) -> Evaluation:
        index = response.value
        if not isinstance(index, int) or not 0 <= index < len(self._options):
            return self._evaluation(0.0, response, "Kies een van de opties.",
                                    Mistake(MistakeKind.UNREADABLE))
        option = self._options[index]
        mistake = None if option.score == 1.0 else Mistake(MistakeKind.WRONG_OPTION)
        return self._evaluation(option.score, response, option.feedback, mistake)

    def accept(self, visitor: StepVisitor) -> Any:
        return visitor.visit_multiple_choice(self)


class MethodStep(Step):
    """Typ de oplossingsmethode. Meerdere methoden kunnen aanvaard zijn, elk met een kwaliteit."""

    def __init__(
            self,
            prompt_latex: str,
            accepted: Sequence[AcceptedMethod],
            catalog: MethodCatalog,
            hints: Sequence[Hint] = (),
    ) -> None:
        super().__init__(prompt_latex, hints)
        if not accepted:
            raise ValueError("Een methodestap heeft minstens één aanvaarde methode nodig.")
        for a in accepted:
            if a.method_id not in catalog:
                raise ValueError(f"Onbekende methode in vraag: '{a.method_id}'.")
        if not any(a.quality == 1.0 for a in accepted):
            raise ValueError("Minstens één aanvaarde methode moet kwaliteit 1.0 hebben.")
        self._accepted = tuple(accepted)
        self._catalog = catalog  # aggregatie: de catalogus bestaat ook zonder deze stap

    @property
    def accepted(self) -> tuple[AcceptedMethod, ...]:
        return self._accepted

    @property
    def catalog(self) -> MethodCatalog:
        return self._catalog

    def best(self) -> AcceptedMethod:
        return max(self._accepted, key=lambda a: a.quality)

    def solution_text(self) -> str:
        return self._catalog.get(self.best().method_id).name

    def grade(self, response: Response) -> Evaluation:
        best = self.best()
        best_name = self._catalog.get(best.method_id).name
        given_id = self._resolve(str(response.value))
        if given_id is None:
            return self._evaluation(
                0.0, response, "Die methode ken ik niet. Kies er een uit de lijst.",
                Mistake(MistakeKind.UNKNOWN_METHOD, expected_method=best.method_id),
            )

        match = self._best_match(given_id)
        if match is not None:
            if match.quality == 1.0:
                return self._evaluation(1.0, response, match.feedback)
            feedback = match.feedback or "Dit werkt, maar het kan sneller."
            return self._evaluation(
                match.quality, response, f"{feedback} Sneller: {best_name}.",
                Mistake(MistakeKind.SLOWER_METHOD, best.method_id, given_id),
            )

        given = self._catalog.get(given_id)
        if isinstance(given, MethodFamily) and given.contains(best.method_id):
            return self._evaluation(
                0.0, response, f"Goede richting, maar welke methode binnen '{given.name}'?",
                Mistake(MistakeKind.TOO_VAGUE, best.method_id, given_id),
            )
        return self._evaluation(
            0.0, response, f"Niet de geschikte methode. Beter: {best_name}.",
            Mistake(MistakeKind.WRONG_METHOD, best.method_id, given_id),
        )

    def accept(self, visitor: StepVisitor) -> Any:
        return visitor.visit_method(self)

    # --- privé hulpmethoden ---
    def _resolve(self, text: str) -> str | None:
        """Een id uit de lijst, of anders een getypte naam die duidelijk overeenkomt."""
        text = text.strip()
        if text in self._catalog:
            return text
        suggestions = self._catalog.suggest(text, k=1, min_score=0.85)
        return suggestions[0].id if suggestions else None

    def _best_match(self, given_id: str) -> AcceptedMethod | None:
        """Aanvaarde methode die overeenkomt; een familie aanvaardt ook elke methode eronder."""
        matches = [a for a in self._accepted
                   if self._catalog.get(a.method_id).contains(given_id)]
        return max(matches, key=lambda a: a.quality) if matches else None


class ExpressionStep(Step):
    """Typ een exacte uitdrukking, bv. de primitieve of een tussenresultaat."""

    def __init__(
            self,
            prompt_latex: str,
            expected: MathExpression,
            up_to_constant: bool = True,
            hints: Sequence[Hint] = (),
    ) -> None:
        super().__init__(prompt_latex, hints)
        self._expected = expected
        self._up_to_constant = up_to_constant

    @property
    def expected(self) -> MathExpression:
        return self._expected

    @property
    def up_to_constant(self) -> bool:
        return self._up_to_constant

    @property
    def asks_final_answer(self) -> bool:
        return True

    def solution_text(self) -> str:
        constant = " + C" if self._up_to_constant else ""
        return f"${self._expected.latex()}{constant}$"

    def grade(self, response: Response) -> Evaluation:
        try:
            given = self._expected.parse(str(response.value))
        except ExpressionError:
            return self._evaluation(
                0.0, response, "Ik kon je antwoord niet lezen. Controleer haakjes en bewerkingen.",
                Mistake(MistakeKind.UNREADABLE),
            )
        if self._expected.equivalent(given, self._up_to_constant):
            return self._evaluation(1.0, response, "Juist!")
        return self._evaluation(0.0, response, "Dat klopt niet.",
                                Mistake(MistakeKind.WRONG_EXPRESSION))

    def accept(self, visitor: StepVisitor) -> Any:
        return visitor.visit_expression(self)
