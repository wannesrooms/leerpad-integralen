"""Tests voor vragen en de drie soorten stappen."""

import pytest

from model.mathexpr import SympyExpression
from model.questions import (
    AcceptedMethod,
    Evaluation,
    ExpressionStep,
    Hint,
    MethodStep,
    MistakeKind,
    MultipleChoiceStep,
    Option,
    Question,
    Response,
    Skill,
    StepVisitor,
    Verdict,
)


# ---------- hulpfuncties om stappen te maken ----------

def carnot_method_step(catalog) -> MethodStep:
    return MethodStep(
        "Welke methode is het meest geschikt voor $\\int \\sin^2 x\\,dx$?",
        accepted=[
            AcceptedMethod("carnot", 1.0),
            AcceptedMethod("dubbele-partiele-integratie", 0.5, "Kan, maar omslachtig."),
        ],
        catalog=catalog,
        hints=[Hint("Even of oneven macht?", 0.2), Hint("Denk aan graad verlagen.", 0.3)],
    )


def carnot_mc_step() -> MultipleChoiceStep:
    return MultipleChoiceStep(
        "Welke methode?",
        options=[Option("Carnot", 1.0), Option("Partiële integratie", 0.5), Option("Simpson", 0.0)],
    )


def carnot_expression_step() -> ExpressionStep:
    return ExpressionStep("Geef een primitieve.", SympyExpression.from_latex(r"\frac{x}{2}-\frac{\sin(2x)}{4}"))


# ---------- waarden ----------

def test_values_check_their_range():
    with pytest.raises(ValueError):
        Hint("te duur", penalty=1.5)
    with pytest.raises(ValueError):
        AcceptedMethod("carnot", 0.0)
    with pytest.raises(ValueError):
        Evaluation(1.2, Verdict.CORRECT)


# ---------- meerkeuze ----------

def test_mc_correct_partial_wrong():
    step = carnot_mc_step()
    assert step.grade(Response(0)).verdict is Verdict.CORRECT
    partial = step.grade(Response(1))
    assert (partial.verdict, partial.score) == (Verdict.PARTIAL, 0.5)
    assert step.grade(Response(2)).mistake.kind is MistakeKind.WRONG_OPTION


def test_mc_needs_a_fully_correct_option():
    with pytest.raises(ValueError):
        MultipleChoiceStep("?", [Option("a", 0.5), Option("b", 0.0)])


# ---------- methode intypen ----------

def test_method_best_by_id_and_by_typed_name(toolbox):
    step = carnot_method_step(toolbox)
    assert step.grade(Response("carnot")).score == 1.0
    assert step.grade(Response("Formules van Carnot")).score == 1.0


def test_method_slower_gives_partial_and_names_faster_one(toolbox):
    result = carnot_method_step(toolbox).grade(Response("dubbele-partiele-integratie"))
    assert result.verdict is Verdict.PARTIAL
    assert result.score == 0.5
    assert "Carnot" in result.feedback
    assert result.mistake.kind is MistakeKind.SLOWER_METHOD


def test_method_wrong_records_what_was_confused(toolbox):
    result = carnot_method_step(toolbox).grade(Response("simpson"))
    assert result.score == 0.0
    assert (result.mistake.expected_method, result.mistake.given_method) == ("carnot", "simpson")


def test_method_family_is_too_vague(toolbox):
    result = carnot_method_step(toolbox).grade(Response("goniometrisch"))
    assert result.mistake.kind is MistakeKind.TOO_VAGUE


def test_accepted_family_accepts_methods_inside(toolbox):
    step = MethodStep("?", [AcceptedMethod("rationaal", 1.0)], toolbox)
    assert step.grade(Response("partieelbreuken")).score == 1.0


def test_method_step_refuses_unknown_accepted_id(toolbox):
    with pytest.raises(ValueError):
        MethodStep("?", [AcceptedMethod("bestaat-niet", 1.0)], toolbox)


def test_hints_lower_the_score_but_not_the_verdict(toolbox):
    result = carnot_method_step(toolbox).grade(Response("carnot", hints_used=2))
    assert result.verdict is Verdict.CORRECT
    assert result.score == pytest.approx(0.5)


def test_hint_access(toolbox):
    step = carnot_method_step(toolbox)
    assert step.hint_count() == 2
    assert step.hint(0).text_latex.startswith("Even")
    assert step.hint(5) is None


# ---------- uitdrukking intypen ----------

def test_expression_accepts_other_correct_form():
    assert carnot_expression_step().grade(Response("(x - sin(x)cos(x))/2 + C")).score == 1.0


def test_expression_wrong_and_unreadable():
    step = carnot_expression_step()
    assert step.grade(Response("x/2")).mistake.kind is MistakeKind.WRONG_EXPRESSION
    assert step.grade(Response("x +* 2")).mistake.kind is MistakeKind.UNREADABLE


# ---------- Liskov: elke stap houdt zich aan hetzelfde contract ----------

@pytest.mark.parametrize("garbage", ["", "???", 99, -1, "x +* 2"])
def test_every_step_grades_garbage_without_exception(toolbox, garbage):
    for step in (carnot_mc_step(), carnot_method_step(toolbox), carnot_expression_step()):
        result = step.grade(Response(garbage))
        assert 0.0 <= result.score <= 1.0
        assert result.verdict is Verdict.WRONG


# ---------- vraag ----------

def make_question(toolbox, steps) -> Question:
    return Question("sin2", SympyExpression.from_latex(r"\int \sin^2 x\,dx"), steps,
                    difficulty=2, skill=Skill.FULL_SOLUTION, target_methods={"carnot"})


def test_question_with_two_steps(toolbox):
    q = make_question(toolbox, [carnot_method_step(toolbox), carnot_expression_step()])
    assert q.is_multistep()
    assert q.step_kinds() == {MethodStep, ExpressionStep}
    assert q.target_methods == frozenset({"carnot"})


def test_question_validates_input(toolbox):
    with pytest.raises(ValueError):
        make_question(toolbox, [])
    with pytest.raises(ValueError):
        Question("q", SympyExpression.from_plain("x"), [carnot_mc_step()], 9, Skill.METHOD_CHOICE)


# ---------- visitor ----------

class NameVisitor(StepVisitor):
    def visit_multiple_choice(self, step):
        return "meerkeuze"

    def visit_method(self, step):
        return "methode"

    def visit_expression(self, step):
        return "uitdrukking"


def test_visitor_dispatches_on_step_type(toolbox):
    q = make_question(toolbox, [carnot_mc_step(), carnot_method_step(toolbox), carnot_expression_step()])
    assert [s.accept(NameVisitor()) for s in q.steps()] == ["meerkeuze", "methode", "uitdrukking"]
