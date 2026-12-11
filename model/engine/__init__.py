"""Het verloop van een quiz: welke vraag komt er, en wat gebeurt er na een antwoord."""

from model.engine.adaptive import AdaptiveStrategy
from model.engine.endless import EndlessStrategy
from model.engine.session import QuizSession
from model.engine.strategies import FixedOrderStrategy, RandomStrategy, SelectionStrategy
from model.engine.strategy_factory import StrategyDeps, StrategyFactory

__all__ = [
    "QuizSession",
    "SelectionStrategy",
    "FixedOrderStrategy",
    "RandomStrategy",
    "AdaptiveStrategy",
    "EndlessStrategy",
    "StrategyDeps",
    "StrategyFactory",
]
