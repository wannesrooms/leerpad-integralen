"""Gedeelde fixtures voor alle testbestanden (pytest vindt dit bestand vanzelf).

De vragenbank inlezen duurt ~10 s (elke integraal gaat door de LaTeX-parser).
Daarom gebeurt dat hier één keer per testrun (scope="session") en delen alle
testbestanden hetzelfde resultaat. Vragen zijn onveranderlijk, dus delen is veilig.
"""

from pathlib import Path

import pytest

from importing import BuildContext, JsonImporter
from model.learner import InMemoryAttemptRepository
from model.mathexpr import SympyExpression
from model.methods import MethodCatalog, load_catalog
from model.questions import Question
from service import QuizService

DATA = Path(__file__).resolve().parent.parent / "data"


@pytest.fixture(scope="session")
def toolbox() -> MethodCatalog:
    """De echte catalogus uit data/methods.json, één keer ingelezen per testrun."""
    return load_catalog(DATA / "methods.json")


@pytest.fixture(scope="session")
def bank(toolbox) -> list[Question]:
    """Alle vragen uit data/questions.json, één keer ingelezen per testrun."""
    return JsonImporter(BuildContext(toolbox, SympyExpression.from_latex)).load(DATA / "questions.json")


@pytest.fixture
def service(toolbox, bank) -> QuizService:
    """Een QuizService op de echte vragen, met een lege opslag in het geheugen (per test)."""
    return QuizService(toolbox, bank, InMemoryAttemptRepository())
