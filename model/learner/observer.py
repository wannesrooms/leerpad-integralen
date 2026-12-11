"""Observer-interface: wie wil weten dat er een poging beoordeeld is."""

from __future__ import annotations

from abc import ABC, abstractmethod

from model.learner.attempt import Attempt


class AttemptObserver(ABC):
    @abstractmethod
    def on_attempt(self, attempt: Attempt) -> None:
        """Wordt opgeroepen na elke beoordeelde stap."""
