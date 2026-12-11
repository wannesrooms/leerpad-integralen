"""Tests voor 'oneindig oefenen' (EndlessStrategy) en 'enkel methodes'."""

import pytest

from model.engine import EndlessStrategy, FixedOrderStrategy, QuizSession, RandomStrategy
from model.questions import ExpressionStep, Skill

@pytest.fixture
def small(service):
    return [service.question(qid) for qid in sorted(q for q in service._by_id)[:6]]


def play(session, n):
    """Beantwoordt n vragen (alle stappen) met een fout antwoord; geeft de gestelde id's."""
    asked = []
    for _ in range(n):
        asked.append(session.current_question().id)
        while True:
            session.submit("0")
            question_before = session.current_question()
            step_before = session.step_index()
            session.advance()
            if session.current_question() is not question_before or session.step_index() == 0:
                break
            assert session.step_index() == step_before + 1
    return asked


def test_first_round_asks_every_question_once(small):
    session = QuizSession("Lien", small, EndlessStrategy(FixedOrderStrategy(), seed=1), length=None)
    first_round = play(session, len(small))
    assert sorted(first_round) == sorted(q.id for q in small)
    assert not session.is_finished()  # en daarna gaat het gewoon verder


def test_repeats_avoid_recent_questions(small):
    cooldown = 3
    session = QuizSession("Lien", small, EndlessStrategy(RandomStrategy(1), cooldown, seed=2), length=None)
    asked = play(session, 40)
    for index in range(len(small), len(asked)):
        assert asked[index] not in asked[index - cooldown:index]


def test_repeats_are_not_always_in_the_same_order(small):
    session = QuizSession("Lien", small, EndlessStrategy(FixedOrderStrategy(), 2, seed=3), length=None)
    asked = play(session, 4 * len(small))
    rounds = [tuple(asked[i:i + len(small)]) for i in range(len(small), len(asked), len(small))]
    assert len(set(rounds)) > 1


def test_endless_with_one_question_just_repeats_it(small):
    session = QuizSession("Lien", small[:1], EndlessStrategy(FixedOrderStrategy()), length=None)
    assert play(session, 3) == [small[0].id] * 3


def test_stop_ends_the_session(small):
    session = QuizSession("Lien", small, FixedOrderStrategy(), length=None)
    session.stop()
    assert session.is_finished() and session.current_step() is None


def test_methods_only_drops_the_primitive_steps(service):
    assert 0 < service.question_count(methods_only=True) < service.question_count()
    for question in service._pool(methods_only=True):
        assert question.skill is Skill.METHOD_CHOICE
        assert not any(isinstance(step, ExpressionStep) for step in question.steps())


def test_without_final_answer_keeps_the_original_intact(service):
    full = next(q for q in service._pool(False) if q.step_count() == 2
                and isinstance(q.steps()[1], ExpressionStep))
    short = full.without_final_answer()
    assert short.step_count() == 1 and full.step_count() == 2
    assert short.id == full.id and short.integral is full.integral
