"""Leest vragen uit JSON (de startset in data/questions.json)."""

from __future__ import annotations

import json
from typing import Any

from importing.importer import QuestionImporter, QuestionImportError
from importing.step_factory import BuildContext, StepFactory
from model.mathexpr import ExpressionError
from model.questions import Question, Skill

APPROVED = "goedgekeurd"  # waarde van het veld "status" (zie beheer.py)


class JsonImporter(QuestionImporter):
    def __init__(self, context: BuildContext) -> None:
        self._context = context

    def parse(self, text: str) -> list[Question]:
        try:
            data = json.loads(text)
        except json.JSONDecodeError as error:
            raise QuestionImportError(f"Geen geldige JSON: {error}") from error

        questions: list[Question] = []
        seen_ids: set[str] = set()
        for number, record in enumerate(data.get("questions", []), start=1):
            label = record.get("id", f"vraag {number}")
            try:
                question = self._build_question(record)
            except (KeyError, ValueError, ExpressionError) as error:
                # KeyError = verplicht veld ontbreekt; ValueError = een invariant faalt
                raise QuestionImportError(f"Fout in '{label}': {error!r}") from error
            if question.id in seen_ids:
                raise QuestionImportError(f"Dubbele vraag-id '{question.id}'.")
            seen_ids.add(question.id)
            questions.append(question)
        return questions

    def parse_record(self, record: dict[str, Any]) -> Question:
        """Eén vraag uit een al ingelezen record (bv. van het lerarenscherm)."""
        try:
            return self._build_question(record)
        except (KeyError, ValueError, TypeError, ExpressionError) as error:
            raise QuestionImportError(f"Fout in '{record.get('id', '?')}': {error}") from error

    def _build_question(self, record: dict[str, Any]) -> Question:
        steps = [StepFactory.create(step, self._context) for step in record["steps"]]
        for method_id in record.get("target_methods", []):
            if method_id not in self._context.catalog:
                raise ValueError(f"onbekende doelmethode '{method_id}'")
        return Question(
            question_id=record["id"],
            integral=self._context.expression_from_latex(record["integral"]),
            steps=steps,
            difficulty=record["difficulty"],
            skill=Skill[record["skill"].upper()],
            target_methods=record.get("target_methods", []),
            author=record.get("author", ""),
            approved=record.get("status") == APPROVED,
        )
