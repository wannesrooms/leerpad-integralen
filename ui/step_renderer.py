"""Visitor die een stap als Streamlit-widget tekent en de invoer teruggeeft.

Het model weet niets van Streamlit: elke Step roept enkel visitor.visit_...(self) op.
Elke visit-methode geeft de ruwe invoer terug (index, methode-id of tekst),
of None zolang de leerling nog niets koos.
"""

from __future__ import annotations

import random

import streamlit as st

from model.mathexpr import ExpressionError
from model.questions import ExpressionStep, MethodStep, MultipleChoiceStep, StepVisitor
from ui.math_keyboard import MathKeyboard, close_brackets


class StreamlitStepRenderer(StepVisitor):
    def __init__(self, key_prefix: str) -> None:
        # unieke sleutels, zodat Streamlit widgets van verschillende stappen niet verwart
        self._key = key_prefix

    def visit_multiple_choice(self, step: MultipleChoiceStep) -> int | None:
        labels = [option.label_latex for option in step.options]
        order = list(range(len(labels)))
        if step.shuffle:
            # vaste volgorde per stap (seed = sleutel), anders verspringt ze bij elke klik
            random.Random(self._key).shuffle(order)
        return st.radio(
            "Kies een antwoord",
            options=order,  # de waarden blijven de oorspronkelijke indexen
            format_func=lambda i: labels[i],
            index=None,
            key=f"{self._key}-mc",
        )

    def visit_method(self, step: MethodStep) -> str | None:
        catalog = step.catalog
        # enkel concrete methoden; families zijn types die je herkent, geen antwoord
        method_ids = [method.id for method in catalog.methods()]
        return st.selectbox(
            "Welke methode?",
            options=method_ids,
            format_func=lambda node_id: catalog.get(node_id).name,
            index=None,
            placeholder="Begin te typen om te zoeken...",
            key=f"{self._key}-method",
        )

    def visit_expression(self, step: ExpressionStep) -> str | None:
        key = f"{self._key}-expr"
        text = st.text_input(
            "Jouw antwoord",
            placeholder="typ of gebruik de knoppen, bv. x/2 - sin(2x)/4",
            key=key,
        )
        MathKeyboard(key).render()
        answer = close_brackets(text.strip())  # ontbrekende ')' aanvullen
        if answer:
            try:
                latex = step.expected.parse(answer).latex()
                st.markdown("Zo lees ik je antwoord:")
                st.latex(latex)
            except ExpressionError:
                st.caption("Dit kan ik nog niet lezen. Controleer haakjes en bewerkingen.")
        return answer or None
