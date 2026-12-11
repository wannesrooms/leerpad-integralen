"""Factory Method voor strategieën: de quiz bewaart enkel een naam ('adaptief', 'vast', ...)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import ClassVar

from model.engine.adaptive import AdaptiveStrategy
from model.engine.strategies import FixedOrderStrategy, RandomStrategy, SelectionStrategy
from model.learner import StudentProfile


@dataclass(frozen=True)
class StrategyDeps:
    """Wat een strategie nodig kan hebben."""

    seed: int | None = None
    profile: StudentProfile | None = None


StrategyBuilder = Callable[[StrategyDeps], SelectionStrategy]


class StrategyFactory:
    _registry: ClassVar[dict[str, tuple[str, StrategyBuilder]]] = {}

    @classmethod
    def register(cls, name: str, label: str, builder: StrategyBuilder) -> None:
        """name = interne naam, label = wat de gebruiker te zien krijgt."""
        cls._registry[name] = (label, builder)

    @classmethod
    def names(cls) -> tuple[str, ...]:
        return tuple(cls._registry)

    @classmethod
    def label(cls, name: str) -> str:
        return cls._registry[name][0]

    @classmethod
    def create(cls, name: str, deps: StrategyDeps | None = None) -> SelectionStrategy:
        try:
            _, builder = cls._registry[name]
        except KeyError:
            raise ValueError(f"Onbekende strategie {name!r}. Gekend: {', '.join(cls.names())}.") from None
        return builder(deps or StrategyDeps())


def _build_adaptive(deps: StrategyDeps) -> SelectionStrategy:
    if deps.profile is None:
        raise ValueError("De adaptieve strategie heeft een leerlingprofiel nodig.")
    return AdaptiveStrategy(deps.profile, deps.seed)


# De eerste in de lijst is de standaardkeuze op het startscherm.
StrategyFactory.register("adaptief", "Aangepast aan mijn niveau", _build_adaptive)
StrategyFactory.register("vast", "Van makkelijk naar moeilijk", lambda deps: FixedOrderStrategy())
StrategyFactory.register("willekeurig", "Willekeurig", lambda deps: RandomStrategy(deps.seed))
