"""Tests voor de SymPy-adapter: leest en vergelijkt uitdrukkingen."""

import pytest

from model.mathexpr import ExpressionError, SympyExpression, check_answer

plain = SympyExpression.from_plain
latex = SympyExpression.from_latex


def test_same_expression_written_differently():
    assert plain("x^2/2").equivalent(plain("0.5*x**2"))


def test_implicit_multiplication_and_functions_without_brackets():
    assert plain("3x sin x").equivalent(plain("3*x*sin(x)"))


def test_latex_against_plain_up_to_constant():
    expected = latex(r"\frac{1}{2}\ln|x^2+1|")
    assert expected.equivalent(plain("ln(x^2+1)/2 + C"), up_to_constant=True)


def test_constant_only_allowed_when_asked():
    assert plain("-cos x + 5").equivalent(plain("-cos(x)"), up_to_constant=True)
    assert not plain("-cos x + 5").equivalent(plain("-cos(x)"), up_to_constant=False)


def test_ln_abs_x_equals_ln_x_up_to_constant():
    assert latex(r"\ln|x|").equivalent(plain("ln(x)"), up_to_constant=True)


def test_belgian_notation_bgtan():
    assert plain("bgtan(x)").equivalent(plain("arctan(x)"))


def test_e_in_latex_is_the_number_e():
    assert latex(r"e^{x}\sin x").equivalent(plain("exp(x)*sin(x)"))


def test_different_expressions_are_not_equivalent():
    assert not plain("sin x").equivalent(plain("cos x"), up_to_constant=True)


def test_carnot_answer_in_another_form():
    # x/2 - sin(2x)/4 en (x - sin(x)cos(x))/2 zijn dezelfde primitieve.
    # Let op: 'sin x cos x' zonder haakjes leest sympy als sin(x*cos(x)).
    assert plain("x/2 - sin(2x)/4").equivalent(plain("(x - sin(x)cos(x))/2"), up_to_constant=True)


@pytest.mark.parametrize("bad", ["", "   ", "x +* 2", "((x"])
def test_unreadable_text_raises_expression_error(bad):
    with pytest.raises(ExpressionError):
        plain(bad)


def test_parse_chooses_latex_when_backslash():
    expr = plain("x").parse(r"\frac{x^2}{2}")
    assert expr.equivalent(plain("x^2/2"))


def test_latex_keeps_original_text_for_display():
    assert latex(r"\int \sin^2 x \, dx").latex() == r"\int \sin^2 x \, dx"


def test_absolute_value_bars_in_plain_text():
    # |x - 1| moet als Abs(x - 1) gelezen worden, niet als 'x - 1' zonder strepen
    expected = latex(r"\frac{1}{2}\ln|x-1| - \frac{1}{2}\ln|x+1|")
    assert expected.equivalent(plain("1/2 ln|x-1| - 1/2 ln|x+1| + C"), up_to_constant=True)
    assert plain("abs(x)").equivalent(plain("|x|"))


def test_x_before_brackets_in_latex_is_multiplication():
    # parse_latex leest x(x-2) anders als een functie met de naam x
    assert latex(r"x(x-2)").equivalent(plain("x^2 - 2x"))
    assert latex(r"\frac{1}{x(x-2)^2}").equivalent(plain("1/(x*(x-2)^2)"))


# --- controle van verwachte antwoorden (check_answer) ---


def _latex(text):
    return SympyExpression.from_latex(text)


def test_check_answer_indefinite_accepts_right_primitive():
    assert check_answer(_latex(r"\int 2x\,dx"), _latex(r"x^2 + 5"))
    assert not check_answer(_latex(r"\int 2x\,dx"), _latex(r"2x^2"))


def test_check_answer_definite_value():
    assert check_answer(_latex(r"\int_{0}^{1} 2x\,dx"), _latex("1"))
    assert not check_answer(_latex(r"\int_{0}^{1} 2x\,dx"), _latex("2"))


def test_check_answer_accepts_area_of_sign_changing_function():
    integral = _latex(r"\int_{0}^{2\pi} \sin x\,dx")
    assert check_answer(integral, _latex("0"))   # de integraal zelf
    assert check_answer(integral, _latex("4"))   # de oppervlakte
    assert not check_answer(integral, _latex("2"))


@pytest.mark.slow  # ~20 s
def test_wortel_die_pas_bestaat_voor_grote_x():
    """√(x² - 4) bestaat niet tussen 0 en 1: de controle zoekt dan verder (x ≥ 2)."""
    integral = _latex(r"\int \sqrt{x^2-4}\,dx")
    goed = r"\frac{x}{2}\sqrt{x^2-4} - 2\ln|x+\sqrt{x^2-4}|"
    fout = r"\frac{x}{2}\sqrt{x^2-4} + 2\ln|x+\sqrt{x^2-4}|"
    assert check_answer(integral, _latex(goed))
    assert not check_answer(integral, _latex(fout))
    # ook een leerling die gewone tekst typt, wordt goed nagekeken
    leerling = plain("x/2*sqrt(x^2-4) - 2 ln|x + sqrt(x^2-4)| + C")
    assert leerling.equivalent(_latex(goed), up_to_constant=True)
    assert not plain("x/2*sqrt(x^2-4) + C").equivalent(_latex(goed), up_to_constant=True)


def test_plain_text_with_latex_braces():
    """Stap 6: x^{2} en e^{x} (accolades zonder backslash) zijn ook leesbaar."""
    from model.mathexpr import SympyExpression
    typed = SympyExpression.from_plain("- 2 x^{2} + 3 e^{x}")
    assert typed.equivalent(SympyExpression.from_plain("-2x^2 + 3e^x"))
