"""Tests voor StepFactory, JsonImporter en de startset in data/questions.json."""

import json
from pathlib import Path

import pytest
import sympy

from importing import BuildContext, JsonImporter, QuestionImportError, StepFactory
from model.mathexpr import SympyExpression, check_answer
from model.questions import ExpressionStep, MultipleChoiceStep, Option, Response, Skill

DATA = Path(__file__).resolve().parent.parent / "data"


@pytest.fixture
def context(toolbox) -> BuildContext:
    return BuildContext(toolbox, SympyExpression.from_latex)


@pytest.fixture
def startset(bank):
    return bank  # de vragenbank, één keer ingelezen in conftest.py


def one_question(**changes) -> str:
    """JSON-tekst met één kleine, geldige vraag; changes overschrijft velden."""
    record = {
        "id": "q1",
        "integral": "\\int x\\,dx",
        "difficulty": 1,
        "skill": "full_solution",
        "steps": [{"kind": "expression", "prompt": "Primitieve?", "expected": "\\frac{x^2}{2}"}],
    }
    record.update(changes)
    return json.dumps({"questions": [record]})


# ---------- StepFactory ----------

def test_factory_refuses_unknown_kind(context):
    with pytest.raises(ValueError, match="Onbekend staptype"):
        StepFactory.create({"kind": "tekening"}, context)


def test_factory_accepts_a_newly_registered_kind(context):
    def build_yes_no(record, ctx):
        return MultipleChoiceStep(record["prompt"], [Option("ja", 1.0), Option("nee", 0.0)])

    StepFactory.register("ja_nee", build_yes_no)
    try:
        step = StepFactory.create({"kind": "ja_nee", "prompt": "Klopt dit?"}, context)
        assert step.grade(Response(0)).score == 1.0
    finally:
        StepFactory._registry.pop("ja_nee")  # registry netjes houden voor andere tests


# ---------- JsonImporter ----------

def test_import_minimal_question(context):
    [q] = JsonImporter(context).parse(one_question())
    assert q.id == "q1" and q.skill is Skill.FULL_SOLUTION
    assert q.steps()[0].grade(Response("x^2/2 + C")).score == 1.0


@pytest.mark.parametrize(
    "bad_json",
    [
        "{dit is geen json",
        one_question(difficulty=7),
        one_question(skill="tekenen"),
        one_question(target_methods=["bestaat-niet"]),
        one_question(steps=[]),
        one_question(steps=[{"kind": "method", "prompt": "?", "accepted": [{"method": "carnot"}]}]),
    ],
)
def test_import_errors_are_reported_clearly(context, bad_json):
    with pytest.raises(QuestionImportError):
        JsonImporter(context).parse(bad_json)


def test_import_refuses_duplicate_ids(context):
    record = json.loads(one_question())["questions"][0]
    with pytest.raises(QuestionImportError, match="Dubbele"):
        JsonImporter(context).parse(json.dumps({"questions": [record, record]}))


# ---------- de startset zelf ----------

def test_startset_loads(startset):
    assert len(startset) >= 100
    assert {q.difficulty for q in startset} == {1, 2, 3, 4, 5}


def test_every_method_question_has_a_hint(startset):
    from model.questions import MethodStep

    for question in startset:
        for step in question.steps():
            if isinstance(step, MethodStep):
                assert step.hint_count() >= 1, question.id


@pytest.mark.slow  # ~30 s: draai met  pytest -m slow  na wijzigingen aan de vragen
def test_startset_answers_are_correct(startset):
    """Elk verwacht antwoord moet kloppen (zelfde controle als het beheerscherm).

    Onbepaald: de afgeleide van de primitieve is de integrand.
    Bepaald: de waarde is de integraal (of de oppervlakte, de integraal van |f|).
    """
    for question in startset:
        for step in question.steps():
            if isinstance(step, ExpressionStep):
                assert check_answer(question.integral, step.expected), question.id


def test_definite_questions_do_not_accept_a_constant_shift(startset):
    """Bij een bepaalde integraal telt '+ C' niet: 1 extra is fout."""
    by_id = {q.id: q for q in startset}
    step = [s for s in by_id["bep-cos-4x"].steps() if isinstance(s, ExpressionStep)][0]
    assert step.grade(Response("1/4")).score == 1.0
    assert step.grade(Response("0.25")).score == 1.0
    assert step.grade(Response("1/4 + 1")).score == 0.0


def test_elke_methode_heeft_een_vraag(startset, toolbox):
    """Na deel 3 heeft elke methode uit de catalogus minstens één vraag."""
    catalog = toolbox
    targets = {m for q in startset for m in q.target_methods}
    zonder = [m.id for m in catalog.methods() if m.id not in targets]
    assert zonder == []


def test_elke_stap_heeft_een_hint(startset):
    """Na deel 4 heeft elke stap van elke vraag minstens één hint."""
    zonder = [q.id for q in startset for step in q.steps() if step.hint_count() == 0]
    assert zonder == []
