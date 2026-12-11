"""ResultRecorder: tweede observer van de QuizSession (naast StudentProfile).

Bewaart elke beoordeelde poging in een AttemptRepository, zodat de leraar
ze in het klasoverzicht ziet. De sessie weet niet dat deze klasse bestaat:
ze verwittigt gewoon al haar observers (Observer-patroon, open-closed).
"""

from __future__ import annotations

from model.learner.attempt import Attempt
from model.learner.observer import AttemptObserver
from model.learner.repository import AttemptRepository


class ResultRecorder(AttemptObserver):
    def __init__(self, repository: AttemptRepository) -> None:
        self._repository = repository  # aggregatie: de opslag leeft langer dan de sessie

    def on_attempt(self, attempt: Attempt) -> None:
        try:
            self._repository.save(attempt)
        except Exception:  # noqa: BLE001
            # Een opslagfout mag het oefenen van de leerling nooit stilleggen.
            pass
