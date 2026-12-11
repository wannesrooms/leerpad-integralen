"""Adapter: past SymPy aan onze MathExpression-interface aan.

Alleen dit bestand importeert sympy. Wil je later een andere bibliotheek,
dan schrijf je een nieuwe adapter en blijft de rest van het model ongewijzigd.
"""

from __future__ import annotations

import random
import re

import sympy
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)

from model.mathexpr.expression import ExpressionError, MathExpression

X = sympy.Symbol("x", real=True)  # reëel: zo vereenvoudigt |x^2+1| tot x^2+1

# Namen die leerlingen typen, ook de Belgische notatie (Bgtan, ...)
_NAMES = {
    "x": X,
    "e": sympy.E,
    "pi": sympy.pi,
    "ln": sympy.log,
    "log": sympy.log,
    "arctan": sympy.atan,
    "bgtan": sympy.atan,
    "arcsin": sympy.asin,
    "bgsin": sympy.asin,
    "arccos": sympy.acos,
    "bgcos": sympy.acos,
    "sqrt": sympy.sqrt,
    "abs": sympy.Abs,
    "wortel": sympy.sqrt,
}
_TRANSFORMS = standard_transformations + (implicit_multiplication_application, convert_xor)
_X_BEFORE_BRACKET = re.compile(r"(?<![A-Za-z\\])x\s*\(")  # x( maar niet in \exp(
_ABS_BARS = re.compile(r"\|([^|]+)\|")  # tekst tussen twee verticale strepen
_CONSTANT_NAMES = {"C", "c", "K", "k"}  # integratieconstante die een leerling erbij schrijft
_SAMPLE_POINTS = 6
# waar we x-waarden kiezen, in deze volgorde
_SAMPLE_INTERVALS = ((0.2, 0.9), (1.1, 2.9), (3.1, 7.0), (-0.9, -0.2), (-7.0, -1.1))
_TOLERANCE = 1e-7


class SympyExpression(MathExpression):
    """Een MathExpression die intern een sympy-uitdrukking bewaart."""

    def __init__(self, expr: sympy.Expr, source_latex: str | None = None) -> None:
        self._expr = expr
        self._source_latex = source_latex

    # ---------- aanmaken (static/class methods, zoals in hoofdstuk 6) ----------
    @classmethod
    def from_latex(cls, text: str) -> SympyExpression:
        """Voor leraren: LaTeX zoals \\frac{1}{2}\\ln|x^2+1|."""
        from sympy.parsing.latex import parse_latex  # pas laden als het nodig is

        try:
            # parse_latex leest x(x - 2) als een functie x(...): maak er x \cdot (x - 2) van
            expr = parse_latex(_X_BEFORE_BRACKET.sub(r"x \\cdot (", text))
        except Exception as error:  # parse_latex gooit verschillende soorten fouten
            raise ExpressionError(f"Kon LaTeX niet lezen: {text!r}") from error
        # parse_latex leest 'e' als een gewone letter en x zonder 'reëel': rechtzetten
        # xreplace (i.p.v. subs) vervangt ook de x in de grenzen/variabele van een integraal
        expr = expr.xreplace({sympy.Symbol("e"): sympy.E, sympy.Symbol("x"): X, sympy.Symbol("pi"): sympy.pi})
        return cls(expr, source_latex=text)

    @classmethod
    def from_plain(cls, text: str) -> SympyExpression:
        """Voor leerlingen: gewone tekst zoals 1/2 ln(x^2+1) of -cos x + C."""
        # accolades zoals in LaTeX (x^{2}, e^{x}) lezen we als gewone haakjes
        text = text.replace("{", "(").replace("}", ")")
        cleaned = _ABS_BARS.sub(r" abs(\1)", text).strip()  # ln|x - 1| wordt ln abs(x - 1)
        if not cleaned:
            raise ExpressionError("Leeg antwoord.")
        try:
            expr = parse_expr(cleaned, local_dict=dict(_NAMES), transformations=_TRANSFORMS)
        except Exception as error:
            raise ExpressionError(f"Kon uitdrukking niet lezen: {text!r}") from error
        if not isinstance(expr, sympy.Basic):
            raise ExpressionError(f"Geen wiskundige uitdrukking: {text!r}")
        return cls(sympy.sympify(expr))

    # ---------- MathExpression-interface ----------
    def latex(self) -> str:
        if self._source_latex is not None:
            return self._source_latex
        # ln i.p.v. log en arctan i.p.v. atan: zoals in de klas
        return sympy.latex(self._expr, ln_notation=True, inv_trig_style="full")

    def parse(self, text: str) -> SympyExpression:
        """Probeert eerst gewone tekst, daarna LaTeX (als er een backslash in staat)."""
        if "\\" in text:
            return SympyExpression.from_latex(text)
        return SympyExpression.from_plain(text)

    def equivalent(self, other: MathExpression, up_to_constant: bool = False) -> bool:
        if not isinstance(other, SympyExpression):
            return False
        a, b = self._expr, other._expr
        if up_to_constant:
            a, b = _drop_constant(a), _drop_constant(b)
        if up_to_constant:
            # twee primitieven zijn gelijk als hun afgeleiden gelijk zijn
            a, b = sympy.diff(a, X), sympy.diff(b, X)
        difference = a - b
        if _is_zero_symbolically(difference):
            return True
        return _is_zero_numerically(difference, a, b)

    def __repr__(self) -> str:
        return f"SympyExpression({self._expr})"


# ---------- hulpfuncties (privé voor deze module) ----------

def _drop_constant(expr: sympy.Expr) -> sympy.Expr:
    """Zet een getypte integratieconstante (C, K, ...) op 0."""
    return expr.subs({s: 0 for s in expr.free_symbols if s.name in _CONSTANT_NAMES})


def _is_zero_symbolically(expr: sympy.Expr) -> bool:
    try:
        return sympy.simplify(expr) == 0
    except Exception:
        return False


def _is_zero_numerically(expr: sympy.Expr, *parts: sympy.Expr) -> bool:
    """Reservecontrole: vul enkele x-waarden in.

    Vangt gevallen op waar simplify het niet vindt, zoals ln|x| tegenover ln(x).
    Eerst x-waarden tussen 0,2 en 0,9 (daar bestaan ln en de meeste wortels).
    Een punt telt enkel mee als beide kanten (`parts`) er reëel zijn. Zijn er te
    weinig zulke punten, dan zoeken we verder op andere intervallen: zo werkt
    het ook voor bv. √(x² - 9), dat pas bestaat vanaf x = 3.
    """
    if expr.free_symbols - {X}:
        return False  # er staan nog andere letters in: niet te vergelijken
    rng = random.Random(42)  # vaste seed, zodat de uitkomst altijd dezelfde is
    checked = 0
    for low, high in _SAMPLE_INTERVALS:
        for _ in range(_SAMPLE_POINTS * 3):
            point = rng.uniform(low, high)
            if not all(_is_real_at(part, point) for part in parts):
                continue  # buiten het domein: dit punt zegt niets
            try:
                value = complex(expr.subs(X, point).evalf())
            except (TypeError, ValueError, ZeroDivisionError):
                continue
            if value != value:  # NaN
                continue
            if abs(value) > _TOLERANCE:
                return False
            checked += 1
            if checked == _SAMPLE_POINTS:
                return True
    return checked > 0


def _is_real_at(expr: sympy.Expr, point: float) -> bool:
    """Is expr in dit punt een eindig reëel getal?"""
    try:
        value = complex(expr.subs(X, point).evalf())
    except (TypeError, ValueError, ZeroDivisionError):
        return False
    return value == value and abs(value.imag) < _TOLERANCE and abs(value.real) < 1e12
