"""Factory Method: maakt uit een record (dict) het juiste Step-object.

Elk staptype registreert een 'builder' onder een naam ('method', 'expression', ...).
Een nieuw staptype toevoegen = één nieuwe builder registreren; de rest blijft dicht
(open-closed principe). Zo staan er nergens lange if/elif-ketens op 'kind'.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, ClassVar

from model.mathexpr import MathExpression
from model.methods import MethodCatalog
from model.questions import (
    AcceptedMethod,
    ExpressionStep,
    Hint,
    MethodStep,
    MultipleChoiceStep,
    Option,
    Step,
)


@dataclass(frozen=True)
class BuildContext:
    """Wat een builder nodig heeft naast het record zelf."""

    catalog: MethodCatalog
    expression_from_latex: Callable[[str], MathExpression]


Builder = Callable[[dict[str, Any], BuildContext], Step]


class StepFactory:
    _registry: ClassVar[dict[str, Builder]] = {}

    @classmethod
    def register(cls, kind: str, builder: Builder) -> None:
        cls._registry[kind] = builder

    @classmethod
    def kinds(cls) -> tuple[str, ...]:
        return tuple(cls._registry)

    @classmethod
    def create(cls, record: dict[str, Any], context: BuildContext) -> Step:
        kind = record.get("kind")
        try:
            builder = cls._registry[kind]
        except KeyError:
            raise ValueError(
                f"Onbekend staptype {kind!r}. Gekend: {', '.join(cls.kinds())}."
            ) from None
        return builder(record, context)


# ---------- de builders van de drie bestaande staptypes ----------

def _hints(record: dict[str, Any]) -> list[Hint]:
    return [Hint(h["text"], h.get("penalty", 0.1)) for h in record.get("hints", [])]


def _build_multiple_choice(record: dict[str, Any], context: BuildContext) -> Step:
    options = [Option(o["label"], o.get("score", 0.0), o.get("feedback", ""))
               for o in record["options"]]
    return MultipleChoiceStep(record["prompt"], options, _hints(record), record.get("shuffle", False))


def _build_method(record: dict[str, Any], context: BuildContext) -> Step:
    accepted = [AcceptedMethod(a["method"], a["quality"], a.get("feedback", ""))
                for a in record["accepted"]]
    return MethodStep(record["prompt"], accepted, context.catalog, _hints(record))


def _build_expression(record: dict[str, Any], context: BuildContext) -> Step:
    expected = context.expression_from_latex(record["expected"])
    return ExpressionStep(record["prompt"], expected, record.get("up_to_constant", True), _hints(record))


StepFactory.register("multiple_choice", _build_multiple_choice)
StepFactory.register("method", _build_method)
StepFactory.register("expression", _build_expression)
