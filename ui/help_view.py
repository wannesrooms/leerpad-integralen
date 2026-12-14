"""View (MVC): de hulppagina 'Methoden', voor leerlingen én leraren.

Twee tabbladen:
- Methoden met voorbeelden: per familie elke methode, wanneer je ze gebruikt, de formules
  en een eigen uitgewerkt voorbeeld in tussenstappen (data/method_help.json, via
  MethodGuideBook). De voorbeelden zijn NIET uit de oefeningen gehaald.
- Toolbox: het schema met alle methoden als afbeelding (assets/toolbox.png, gemaakt uit
  assets/toolbox_figuur.tex).
"""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from model.methods import Comparison, Method, MethodCatalog, MethodGuide, MethodGuideBook, WorkedExample
from ui.theme import hero

TOOLBOX_IMAGE = Path(__file__).resolve().parent.parent / "assets" / "toolbox.png"


class MethodsHelpView:
    def __init__(self, catalog: MethodCatalog, guides: MethodGuideBook) -> None:
        self._catalog = catalog
        self._guides = guides

    def render(self) -> None:
        hero("Methoden: wanneer gebruik je wat?",
             "Per type integrand de methoden, de formules en uitgewerkte voorbeelden.")
        methods_tab, toolbox_tab = st.tabs(["📘 Methoden met voorbeelden", "🧰 Toolbox: overzicht"])
        with methods_tab:
            self._render_methods()
        with toolbox_tab:
            self._render_toolbox()
        st.caption("[← Terug naar de quiz](/)")

    # ---------- tabblad 1 ----------
    def _render_methods(self) -> None:
        st.markdown(
            "**Zo zoek je een methode.** Kijk eerst of je de integraal kunt **herschrijven**, "
            "**opsplitsen** of als **grondintegraal** herkent (de eerste groep). Lukt dat niet, "
            "kijk dan naar de vorm: een goniometrische functie, een breuk van veeltermen, een wortel... "
            "Probeer een voorbeeld eerst zelf en open dan pas de uitwerking.")
        search = st.text_input("Zoek een methode", placeholder="bv. substitutie, Carnot, wortel",
                               key="help-zoek").strip().lower()
        for family in self._catalog.families():
            methods = [m for m in family.leaves() if self._matches(m, search)]
            if not methods:
                continue
            with st.expander(f"**{family.name}** ({len(methods)})", expanded=bool(search)):
                for comparison in self._guides.comparisons(family.id):
                    if any(m.id in comparison.method_ids for m in methods):
                        self._render_comparison(comparison)
                for method in methods:
                    self._render_method(method)

    def _matches(self, method: Method, search: str) -> bool:
        if not search:
            return True
        guide = self._guides.guide(method.id)
        tip = guide.tip if guide else ""
        text = " ".join([method.name, method.when_to_use, tip, *method.aliases]).lower()
        return search in text

    @staticmethod
    def _render_comparison(comparison: Comparison) -> None:
        with st.container(border=True):
            st.markdown(f"#### ⚖️ {comparison.title}")
            header, *rows = comparison.rows
            lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
            lines += ["| " + " | ".join(row) + " |" for row in rows]
            st.markdown("\n".join(lines))
            if comparison.note:
                st.info(comparison.note)

    def _render_method(self, method: Method) -> None:
        guide = self._guides.guide(method.id)
        with st.container(border=True):
            st.markdown(f"#### {method.name}")
            if method.when_to_use:
                st.markdown(f"**Wanneer?** {method.when_to_use}")
            if guide is None:
                return
            if guide.tip:
                st.caption(f"💡 {guide.tip}")
            self._render_formulas(guide)
            for number, example in enumerate(guide.examples, start=1):
                self._render_example(method, number, example)
            related = [self._catalog.get(r).name for r in method.related if r in self._catalog]
            if related:
                st.caption("Vaak samen of daarna nodig: " + ", ".join(related))

    @staticmethod
    def _render_formulas(guide: MethodGuide) -> None:
        if not guide.formulas:
            return
        st.markdown(f"**{guide.formulas_title or 'Formules'}**")
        columns = st.columns(2 if len(guide.formulas) > 1 else 1)
        for number, formula in enumerate(guide.formulas):
            with columns[number % len(columns)]:
                st.caption(formula.label)
                st.latex(formula.latex)

    @staticmethod
    def _render_example(method: Method, number: int, example: WorkedExample) -> None:
        title = f"Voorbeeld {number}" + (f": {example.title}" if example.title else "")
        st.markdown(f"**{title}**")
        st.latex(example.integral_latex)
        with st.expander("Toon de uitwerking in stappen"):
            for step_number, step in enumerate(example.steps, start=1):
                st.markdown(f"**Stap {step_number}.** {step.text}")
                if step.latex:
                    st.latex(step.latex)
            st.markdown("**Uitkomst**")
            st.latex(rf"\boxed{{{example.result_latex}}}")

    # ---------- tabblad 2 ----------
    @staticmethod
    def _render_toolbox() -> None:
        st.markdown("Herken eerst het **type integrand** (de vier kaders), kies dan de methode. "
                    "De pijlen tonen hoe het ene type naar het andere leidt.")
        if TOOLBOX_IMAGE.exists():
            st.image(str(TOOLBOX_IMAGE), width="stretch",
                     caption="Toolbox van integratiemethoden: per type integrand wat je herkent (⇒) "
                             "en welke methode je kiest.")
        else:
            st.warning("De afbeelding assets/toolbox.png ontbreekt.")
