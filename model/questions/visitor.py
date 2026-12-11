"""Visitor-interface: laat bv. de View per staptype iets anders doen zonder isinstance."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from model.questions.steps import ExpressionStep, MethodStep, MultipleChoiceStep


class StepVisitor(ABC):
    @abstractmethod
    def visit_multiple_choice(self, step: MultipleChoiceStep) -> Any: ...

    @abstractmethod
    def visit_method(self, step: MethodStep) -> Any: ...

    @abstractmethod
    def visit_expression(self, step: ExpressionStep) -> Any: ...
