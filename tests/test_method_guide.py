"""Uitleg bij de methoden (data/method_help.json): volledig, juist en niet uit de oefeningen."""

import math
from pathlib import Path

import pytest
import sympy

from model.mathexpr import SympyExpression
from model.mathexpr.checks import check_answer
from model.mathexpr.sympy_expression import X
from model.methods import MethodGuideBook

DATA = Path(__file__).resolve().parent.parent / "data"
POINTS = (0.37, 0.71, 1.23, 2.9, 3.6, -0.43, -1.7)


@pytest.fixture(scope="module")
def guides() -> MethodGuideBook:
    return MethodGuideBook.load(DATA / "method_help.json")


def test_every_method_has_a_worked_example(guides, toolbox):
    for method in toolbox.methods():
        guide = guides.guide(method.id)
        assert guide is not None and guide.examples, f"geen voorbeeld bij {method.id}"
        for example in guide.examples:
            assert len(example.steps) >= 2, f"te weinig tussenstappen bij {method.id}"


def test_no_unknown_methods(guides, toolbox):
    known = {m.id for m in toolbox.methods()}
    assert set(guides.method_ids()) <= known
    for comparison in guides.comparisons():
        assert set(comparison.method_ids) <= known


EXAMPLES = MethodGuideBook.load(DATA / "method_help.json").examples()


@pytest.mark.parametrize("method_id, example", EXAMPLES, ids=[m for m, _ in EXAMPLES])
def test_worked_example_is_correct(method_id, example):
    """Elke uitkomst is echt een primitieve: afleiden geeft de integrand terug."""
    f = SympyExpression.from_plain(example.integrand)
    F = SympyExpression.from_plain(example.primitive)
    integral = SympyExpression(sympy.Integral(f._expr, X))
    assert check_answer(integral, F), f"{method_id}: {example.primitive} is geen primitieve"


def _values(expr, points=POINTS):
    g = sympy.lambdify(X, expr, "math")
    found = []
    for p in points:
        try:
            v = complex(g(p))
        except (ValueError, ZeroDivisionError, OverflowError, TypeError):
            continue
        if abs(v.imag) < 1e-12 and math.isfinite(v.real):
            found.append((p, v.real))
    return found


def test_examples_are_not_copied_from_the_exercises(guides, bank):
    """Een voorbeeld mag geen vraag uit de bank zijn, ook niet op een constante factor na."""
    bank_values = []
    for question in bank:
        integ = question.integral._expr
        if isinstance(integ, sympy.Integral) and len(integ.limits[0]) == 1:
            bank_values.append((question.id, dict(_values(integ.function))))
    for method_id, example in guides.examples():
        mine = dict(_values(SympyExpression.from_plain(example.integrand)._expr))
        for qid, theirs in bank_values:
            common = [p for p in mine if p in theirs and abs(theirs[p]) > 1e-9]
            if len(common) < 3:
                continue
            ratios = [mine[p] / theirs[p] for p in common]
            assert max(ratios) - min(ratios) > 1e-6, f"voorbeeld bij {method_id} lijkt op vraag {qid}"


def test_double_integration_example_is_not_the_classic_one(guides):
    """e^x sin x stond al als typisch voorbeeld: de hulppagina toont het niet nog eens."""
    integrands = [e.integrand for e in guides.guide("dubbele-partiele-integratie").examples]
    assert "e^x*sin(x)" not in integrands
