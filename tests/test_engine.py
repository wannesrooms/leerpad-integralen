"""Tests voor strategieën, de StrategyFactory en de QuizSession."""

import pytest

from model.engine import (
    FixedOrderStrategy,
    QuizSession,
    RandomStrategy,
    StrategyDeps,
    StrategyFactory,
)
from model.learner import AttemptObserver
from model.questions import Verdict

@pytest.fixture
def pool(bank):
    return bank  # de vragenbank, één keer ingelezen in conftest.py


class Recorder(AttemptObserver):
    """Test-observer die alles onthoudt wat hij te horen krijgt."""

    def __init__(self):
        self.seen = []

    def on_attempt(self, attempt):
        self.seen.append(attempt)


def by_id(pool, question_id):
    return next(q for q in pool if q.id == question_id)


@pytest.fixture
def small(pool):
    """Twee vaste vragen, zodat de sessietests niet afhangen van de rest van de vragenbank."""
    return [by_id(pool, "x-exp-pi"), by_id(pool, "x-substitutie-cos")]


# ---------- strategieën ----------

def test_fixed_order_goes_from_easy_to_hard(pool):
    strategy, asked, order = FixedOrderStrategy(), [], []
    while (q := strategy.next_question(pool, asked)) is not None:
        asked.append(q.id)
        order.append(q.difficulty)
    assert order == sorted(order) and len(order) == len(pool)


def test_random_with_seed_is_repeatable_and_never_repeats(pool):
    def run(seed):
        strategy, asked = RandomStrategy(seed), []
        while (q := strategy.next_question(pool, asked)) is not None:
            asked.append(q.id)
        return asked

    assert run(1) == run(1)
    assert sorted(run(1)) == sorted(q.id for q in pool)


@pytest.mark.parametrize("strategy", [FixedOrderStrategy(), RandomStrategy(0)])
def test_every_strategy_returns_none_when_all_asked(pool, strategy):
    assert strategy.next_question(pool, [q.id for q in pool]) is None


def test_factory_knows_both_and_refuses_unknown():
    assert isinstance(StrategyFactory.create("vast"), FixedOrderStrategy)
    assert isinstance(StrategyFactory.create("willekeurig", StrategyDeps(seed=3)), RandomStrategy)
    with pytest.raises(ValueError):
        StrategyFactory.create("toverstaf")


# ---------- sessie ----------

def test_session_walks_through_steps_and_questions(small):
    session = QuizSession("Lien", small, FixedOrderStrategy(), length=2)
    assert session.current_question().id == "x-exp-pi"          # niveau 1, alfabetisch eerst
    assert session.submit(0).verdict is Verdict.CORRECT          # meerkeuze, eerste optie
    assert session.advance()
    assert session.current_question().id == "x-substitutie-cos"
    session.submit("substitutie-afgeleide")
    session.advance()
    assert session.step_index() == 1                             # tweede stap, zelfde vraag
    session.submit("sin(x^2) + C")
    assert not session.advance()                                 # length=2: klaar
    assert session.is_finished()
    assert session.average_score() == 1.0


def test_observers_hear_every_attempt(small):
    session = QuizSession("Lien", small, FixedOrderStrategy(), length=1)
    recorder = Recorder()
    session.add_observer(recorder)
    session.submit(2)
    [attempt] = recorder.seen
    assert (attempt.student, attempt.question_id) == ("Lien", "x-exp-pi")
    assert attempt.evaluation.verdict is Verdict.WRONG


def test_hints_are_counted_and_reset_per_step(small):
    session = QuizSession("Lien", small, FixedOrderStrategy(), length=2)
    assert session.request_hint() is not None
    assert session.request_hint() is None                        # deze stap heeft maar één hint
    assert session.submit(0).score == pytest.approx(0.8)         # 1.0 min 0.2 hintaftrek
    session.advance()
    assert session.hints_used() == 0


def test_length_never_exceeds_pool(pool):
    assert QuizSession("Lien", pool, FixedOrderStrategy(), length=len(pool) + 5).length == len(pool)


def test_preconditions_are_guarded(small):
    session = QuizSession("Lien", small, FixedOrderStrategy(), length=1)
    with pytest.raises(RuntimeError):
        session.advance()                                        # nog niet beantwoord
    session.submit(0)
    with pytest.raises(RuntimeError):
        session.submit(0)                                        # al beantwoord
    session.advance()
    with pytest.raises(RuntimeError):
        session.request_hint()                                   # quiz afgelopen


def test_session_needs_questions():
    with pytest.raises(ValueError):
        QuizSession("Lien", [], FixedOrderStrategy(), length=3)
