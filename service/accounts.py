"""Leraren registreren, inloggen en (door de beheerder) een nieuwe pincode geven.

Apart van de QuizService (SRP): die gaat over vragen en quizzen, deze over wie er is.
Bewaart enkel een hash van elke pincode. Na MAX_FAILURES foute pincodes na elkaar
moet je LOCK_SECONDS wachten, zodat niemand pincodes kan blijven raden.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from datetime import datetime

from model.accounts import (
    AccountError,
    Teacher,
    TeacherRecord,
    TeacherRepository,
    check_name,
    check_pin,
    hash_pin,
    username_for,
    verify_pin,
)

MAX_FAILURES = 5
LOCK_SECONDS = 60


class AccountService:
    def __init__(self, repository: TeacherRepository,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self._repository = repository
        self._clock = clock
        self._lock = threading.Lock()
        self._failures: dict[str, tuple[int, float]] = {}  # gebruikersnaam -> (aantal, laatste)

    def register(self, name: str, pin: str, pin_again: str) -> Teacher:
        """Nieuwe leraar. AccountError als de naam al bestaat of de pincode niet goed is."""
        name = check_name(name)
        check_pin(pin, pin_again)
        username = username_for(name)
        if self._repository.get(username) is not None:
            raise AccountError(f"Er is al een leraar '{name}'. Ben jij dat? Log dan in. "
                               "Anders: kies een andere naam (bv. met je voornaam erbij).")
        pin_hash, salt = hash_pin(pin)
        try:
            self._repository.add(TeacherRecord(username, name, pin_hash, salt, datetime.now()))
        except ValueError as error:  # net tegelijk door iemand anders geregistreerd
            raise AccountError(str(error)) from error
        return Teacher(username, name)

    def login(self, name: str, pin: str) -> Teacher:
        """De leraar, of AccountError (foute naam/pincode, of even geblokkeerd)."""
        username = username_for(name)
        self._check_not_locked(username)
        record = self._repository.get(username)
        if record is None or not verify_pin(pin, record.pin_hash, record.salt):
            self._fail(username)
            raise AccountError("Naam of pincode klopt niet.")
        with self._lock:
            self._failures.pop(username, None)
        return Teacher(record.username, record.name)

    def reset_pin(self, username: str, new_pin: str, by: Teacher) -> None:
        """De beheerder geeft een leraar die de pincode vergat een nieuwe."""
        if not by.is_admin:
            raise PermissionError("Enkel de beheerder mag een pincode wijzigen.")
        check_pin(new_pin)
        record = self._repository.get(username)
        if record is None:
            raise AccountError(f"Onbekende leraar '{username}'.")
        pin_hash, salt = hash_pin(new_pin)
        self._repository.update(TeacherRecord(record.username, record.name, pin_hash, salt, record.created))
        with self._lock:
            self._failures.pop(username, None)

    def get(self, username: str) -> Teacher | None:
        record = self._repository.get(username)
        return Teacher(record.username, record.name) if record else None

    def teachers(self) -> list[Teacher]:
        return [Teacher(r.username, r.name) for r in self._repository.all()]

    def records(self) -> list[TeacherRecord]:
        return self._repository.all()

    # ---------- raden tegengaan ----------
    def _check_not_locked(self, username: str) -> None:
        with self._lock:
            count, last = self._failures.get(username, (0, 0.0))
        wait = LOCK_SECONDS - (self._clock() - last)
        if count >= MAX_FAILURES and wait > 0:
            raise AccountError(f"Te veel foute pincodes. Probeer opnieuw over {int(wait) + 1} seconden.")

    def _fail(self, username: str) -> None:
        with self._lock:
            count, last = self._failures.get(username, (0, 0.0))
            if count >= MAX_FAILURES:  # wachttijd voorbij: opnieuw beginnen tellen
                count = 0
            self._failures[username] = (count + 1, self._clock())
