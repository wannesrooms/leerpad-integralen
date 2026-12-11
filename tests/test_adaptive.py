"""Tests voor de AdaptiveStrategy, met de echte startset van vragen."""

import pytest

from model.engine import AdaptiveStrategy, StrategyDeps, StrategyFactory
from model.learner import StudentProfile
from model.questions import MethodStep, MultipleChoiceStep

@pytest.fixture
def pool(bank):
    return bank  # de vragenbank, één keer ingelezen in conftest.py


def test_starts_at_level_one(pool):
    question = AdaptiveStrategy(StudentProfile("Lien")).next_question(pool, [])
    assert question.difficulty == 1


def test_follows_the_level_with_now_and_then_a_refresher(pool):
    levels = [AdaptiveStrategy(StudentProfile("Lien", start_level=4), seed=s).next_question(pool, []).difficulty
              for s in range(60)]
    assert set(levels) == {3, 4}                      # niveau 4, soms een opfrisser van niveau 3
    assert levels.count(4) > levels.count(3)


def test_review_comes_first_and_one_level_lower(pool):
    profile = StudentProfile("Lien", start_level=4)
    profile._review.append("carnot")  # testje: rechtstreeks in de wachtrij
    question = AdaptiveStrategy(profile).next_question(pool, [])
    assert "carnot" in question.target_methods
    candidates = [q for q in pool if "carnot" in q.target_methods]
    assert abs(question.difficulty - 3) == min(abs(q.difficulty - 3) for q in candidates)
    assert profile.review_queue() == ()


def test_review_without_matching_question_is_skipped(pool):
    profile = StudentProfile("Lien")
    profile._review.append("methode-zonder-vragen")  # geen enkele vraag oefent deze methode
    assert AdaptiveStrategy(profile).next_question(pool, []).difficulty == 1


def test_weak_method_near_level_is_preferred(pool):
    profile = StudentProfile("Lien", start_level=3)
    profile._mastery["carnot"] = 0.2  # zwak
    question = AdaptiveStrategy(profile).next_question(pool, [])
    assert "carnot" in question.target_methods and 2 <= question.difficulty <= 3


def test_returns_none_when_everything_asked(pool):
    assert AdaptiveStrategy(StudentProfile("Lien")).next_question(pool, [q.id for q in pool]) is None


def test_factory_needs_a_profile_for_adaptive():
    with pytest.raises(ValueError):
        StrategyFactory.create("adaptief")
    assert isinstance(StrategyFactory.create("adaptief", StrategyDeps(profile=StudentProfile("Lien"))),
                      AdaptiveStrategy)


def wrong_answer(step):
    """Een zeker fout antwoord voor elk soort stap."""
    if isinstance(step, MultipleChoiceStep):
        return next(i for i, option in enumerate(step.options) if option.score == 0)
    if isinstance(step, MethodStep):
        accepted = {a.method_id for a in step.accepted}
        return next(m.id for m in step.catalog.methods() if m.id not in accepted)
    return "0"


def test_wrong_answers_lead_to_easier_questions(service):
    """Volledig verloop vanaf niveau 3: de leerling antwoordt telkens fout."""
    profile = StudentProfile("Lien", start_level=3)
    session = service.start_practice(profile, "adaptief", length=6)
    assert session.current_question().difficulty in (2, 3)   # 2 = opfrisser

    while profile.level == 3:                       # fout tot het niveau zakt
        session.submit(wrong_answer(session.current_step()))
        session.advance()
    assert profile.level == 2

    if session.step_index() > 0:                    # rest van de huidige vraag afwerken
        while session.step_index() > 0:
            session.submit(wrong_answer(session.current_step()))
            session.advance()
    assert session.current_question().difficulty <= 2   # makkelijkere vraag
    assert profile.weakest_methods()


# ---------- stap 6: meer willekeur, zelfde adaptiviteit ----------
def test_first_question_varies_but_stays_on_level(pool):
    firsts = {AdaptiveStrategy(StudentProfile("Lien"), seed=s).next_question(pool, []).id
              for s in range(40)}
    assert len(firsts) >= 6                                   # niet telkens dezelfde
    assert all(q.difficulty == 1 for q in pool if q.id in firsts)


def test_same_seed_gives_same_question(pool):
    a = AdaptiveStrategy(StudentProfile("Lien"), seed=7).next_question(pool, [])
    b = AdaptiveStrategy(StudentProfile("Lien"), seed=7).next_question(pool, [])
    assert a.id == b.id


def test_next_question_prefers_another_method(pool):
    """Na een vraag op methode M komt (als het kan) een vraag zonder M."""
    profile = StudentProfile("Lien", start_level=3)
    strategy = AdaptiveStrategy(profile, seed=1)
    first = strategy.next_question(pool, [])
    for seed in range(10):
        second = AdaptiveStrategy(profile, seed=seed).next_question(pool, [first.id])
        assert not second.target_methods & first.target_methods
        assert second.difficulty in (2, 3)


def test_small_level_is_widened_with_the_next_level(pool):
    few = [q for q in pool if q.difficulty == 1][:3] + [q for q in pool if q.difficulty == 2]
    levels = {AdaptiveStrategy(StudentProfile("Lien"), seed=s).next_question(few, []).difficulty
              for s in range(30)}
    assert levels == {1, 2}


# ---------- stap 6b: opfrisser en plafond ----------
def test_never_more_than_one_level_above(pool):
    """Zonder vragen op niveau 1 en 2 krijgt een leerling van niveau 1 hoogstens niveau 2... of
    als die er niet zijn, de makkelijkste die er is. Nooit zomaar 3 niveaus hoger."""
    without_two = [q for q in pool if q.difficulty != 2]
    for seed in range(30):
        q = AdaptiveStrategy(StudentProfile("Lien"), seed=seed).next_question(without_two, [])
        assert q.difficulty == 1
    only_hard = [q for q in pool if q.difficulty >= 3]
    for seed in range(10):
        q = AdaptiveStrategy(StudentProfile("Lien"), seed=seed).next_question(only_hard, [])
        assert q.difficulty == 3                         # de makkelijkste in een 'moeilijke' quiz


def test_level_two_never_gets_level_four_or_five(pool):
    for seed in range(60):
        q = AdaptiveStrategy(StudentProfile("Lien", start_level=2), seed=seed).next_question(pool, [])
        assert q.difficulty in (1, 2)
