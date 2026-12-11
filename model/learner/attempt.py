"""Eén beoordeelde poging op één stap. Dit is wat observers te horen krijgen."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from model.questions import Evaluation, Response


@dataclass(frozen=True)
class Attempt:
    quiz_code: str
    student: str
    question_id: str
    step_index: int  # vanaf 0
    response: Response
    evaluation: Evaluation
    methods: frozenset[str]  # de doelmethoden van de vraag
    difficulty: int
    timestamp: datetime = field(default_factory=datetime.now)
    step_count: int = 1  # aantal stappen van de vraag: step_index == step_count - 1 = vraag af

    @property
    def completes_question(self) -> bool:
        """Is dit de laatste stap van de vraag (de oefening is dan afgerond)?"""
        return self.step_index >= self.step_count - 1
