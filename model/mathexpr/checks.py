"""Controle van verwachte antwoorden: klopt de oplossing bij de integraal?

Hoort bij de SymPy-adapter (enkel dit pakket kent sympy). Wordt gebruikt door
de tests en door het beheerscherm.
"""

from __future__ import annotations

import mpmath
import sympy

from model.mathexpr.expression import MathExpression
from model.mathexpr.sympy_expression import X, SympyExpression

_TOLERANCE = 1e-6


def check_answer(integral: MathExpression, expected: MathExpression) -> bool:
    """Onbepaalde integraal: is de afgeleide van `expected` de integrand?
    Bepaalde integraal: is `expected` de waarde van de integraal, of van de
    integraal van |f| (de oppervlakte)?
    """
    if not isinstance(integral, SympyExpression) or not isinstance(expected, SympyExpression):
        return False
    integ = integral._expr
    if not isinstance(integ, sympy.Integral):
        return False
    f = integ.function
    limits = integ.limits[0]
    if len(limits) == 1:  # onbepaald
        derivative = SympyExpression(sympy.diff(expected._expr, X))
        return derivative.equivalent(SympyExpression(f))
    _, a, b = limits
    try:
        value = complex(expected._expr.evalf())
    except (TypeError, ValueError):
        return False
    for candidate in (f, sympy.Abs(f)):
        try:
            g = sympy.lambdify(X, candidate, "mpmath")
            exact = complex(mpmath.quad(g, mpmath.linspace(float(a), float(b), 61)))  # opgesplitst: |f| heeft knikken
        except (TypeError, ValueError, ZeroDivisionError):
            continue
        if abs(exact - value) < _TOLERANCE * max(1.0, abs(exact)):
            return True
    return False
