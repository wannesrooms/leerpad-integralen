"""View (MVC): de hulppagina 'Methoden', voor leerlingen én leraren.

Alles komt uit data/methods.json (wanneer gebruik je een methode, een voorbeeld) en uit
de goedgekeurde vragenbank (uitgewerkte voorbeelden). Een nieuwe methode of vraag
verschijnt hier dus vanzelf; deze pagina heeft geen eigen tekst nodig.
"""

from __future__ import annotations

import streamlit as st

from model.methods import Method
from service import QuizService
from ui.theme import hero


class MethodsHelpView:
    def __init__(self, service: QuizService) -> None:
        self._service = service

    def render(self) -> None:
        hero("Methoden: wanneer gebruik je wat?",
             "Per familie de methoden, wanneer je ze gebruikt en voorbeelden.")
        st.markdown(
            "**Zo zoek je een methode.** Kijk eerst of je de integraal kunt **herschrijven**, "
            "**opsplitsen** of als **grondintegraal** herkent (de eerste familie). Lukt dat niet, "
            "kijk dan naar de vorm: een goniometrische functie, een breuk van veeltermen, een wortel... "
            "Elke familie hieronder hoort bij zo'n vorm.")
        search = st.text_input("Zoek een methode", placeholder="bv. substitutie, Carnot, wortel",
                               key="help-zoek").strip().lower()
        catalog = self._service.catalog()
        for family in catalog.families():
            methods = [m for m in family.leaves() if self._matches(m, search)]
            if not methods:
                continue
            with st.expander(f"**{family.name}** ({len(methods)})", expanded=bool(search)):
                for method in methods:
                    self._render_method(method)
        st.caption("[← Terug naar de quiz](/)")

    @staticmethod
    def _matches(method: Method, search: str) -> bool:
        if not search:
            return True
        text = " ".join([method.name, method.when_to_use, *method.aliases]).lower()
        return search in text

    def _render_method(self, method: Method) -> None:
        catalog = self._service.catalog()
        with st.container(border=True):
            st.markdown(f"#### {method.name}")
            if method.when_to_use:
                st.markdown(f"**Wanneer?** {method.when_to_use}")
            if method.example_latex:
                st.markdown("**Typisch voorbeeld:**")
                st.latex(method.example_latex)
            examples = self._service.method_examples(method.id)
            if examples:
                st.markdown("**Uit de oefeningen:**")
                for integral, primitive in examples:
                    st.latex(integral)
                    with st.expander("Toon een primitieve"):
                        st.latex(rf"F(x) = {primitive} + C")
            related = [catalog.get(r).name for r in method.related if r in catalog]
            if related:
                st.caption("Vaak samen of daarna nodig: " + ", ".join(related))
