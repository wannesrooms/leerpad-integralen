"""Een ingelogde leraar (of de beheerder) en wat die mag.

Elke eigen vraag en elke quiz heeft een eigenaar (de gebruikersnaam van de leraar).
Een gewone leraar beheert enkel wat van hem of haar is; de beheerder mag alles.
"""

from __future__ import annotations

from dataclasses import dataclass

ADMIN_USERNAME = "beheerder"  # gereserveerd: niemand kan zich zo registreren


@dataclass(frozen=True)
class Teacher:
    """Onveranderlijk: rechten veranderen niet tijdens een sessie."""

    username: str           # bv. "an peeters" (de naam in kleine letters); zo staat het bij elke vraag
    name: str               # wat anderen zien, bv. "An Peeters"
    is_admin: bool = False  # beheerder: keurt vragen goed of af en mag alles bewerken

    def can_manage(self, owner: str) -> bool:
        """Mag deze leraar iets van 'owner' (een vraag, een quiz) wijzigen of verwijderen?

        owner "" = van niemand (bv. van vóór de leraaraccounts): enkel de beheerder.
        """
        return self.is_admin or (bool(owner) and owner == self.username)

    @classmethod
    def admin(cls) -> Teacher:
        return cls(ADMIN_USERNAME, "Beheerder", is_admin=True)
