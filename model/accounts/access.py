"""De eerste deur van het lerarenscherm: het algemene wachtwoord (of dat van de beheerder).

Het algemene wachtwoord deel je met alle leraren (bv. op KlasCement). Het houdt
leerlingen buiten. Daarachter kiest elke leraar een eigen naam en pincode, zodat de
app weet van wie een vraag of quiz is. Met het beheerderswachtwoord ben je meteen beheerder.
Beide wachtwoorden staan in de secrets; deze klasse kent geen Streamlit.
"""

from __future__ import annotations

import hmac
from enum import Enum


class Access(Enum):
    NONE = "geen"
    TEACHER = "leraar"   # nog naam + pincode nodig
    ADMIN = "beheerder"


class AccessGate:
    def __init__(self, shared_password: str | None, admin_password: str | None = None) -> None:
        self._shared = (shared_password or "").strip()
        self._admin = (admin_password or "").strip()

    @property
    def is_configured(self) -> bool:
        """Is er een algemeen wachtwoord? Zonder: lokaal open (als beheerder), online dicht."""
        return bool(self._shared)

    @property
    def has_admin(self) -> bool:
        return bool(self._admin)

    def check(self, given: str) -> Access:
        given = given.strip()
        if self._admin and _same(given, self._admin):
            return Access.ADMIN
        if self._shared and _same(given, self._shared):
            return Access.TEACHER
        return Access.NONE


def _same(a: str, b: str) -> bool:
    # compare_digest: even snel bij elk fout teken (geen hints via de wachttijd)
    return hmac.compare_digest(a.encode(), b.encode())
