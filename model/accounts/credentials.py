"""Naam en pincode van een leraar: regels, en de pincode veilig bewaren.

De pincode wordt nooit zelf bewaard, enkel een 'hash' (PBKDF2 met een willekeurig zout).
Zelfs wie de databank kan lezen, kent de pincodes dus niet.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets

from model.accounts.teacher import ADMIN_USERNAME

MIN_PIN = 4
ITERATIONS = 200_000


class AccountError(ValueError):
    """Een naam of pincode die niet mag (de boodschap is voor de leraar bedoeld)."""


def username_for(name: str) -> str:
    """'  An  Peeters ' wordt 'an peeters': hoofdletters en dubbele spaties tellen niet."""
    return " ".join(name.split()).lower()


def check_name(name: str) -> str:
    """Geeft de opgekuiste naam terug, of AccountError."""
    clean = " ".join(name.split())
    if len(clean) < 2:
        raise AccountError("Vul je naam in (minstens 2 tekens).")
    if len(clean) > 40:
        raise AccountError("Je naam is te lang (hoogstens 40 tekens).")
    if username_for(clean) == ADMIN_USERNAME:
        raise AccountError("Die naam is voorbehouden. Kies een andere.")
    return clean


def check_pin(pin: str, again: str | None = None) -> None:
    if len(pin) < MIN_PIN:
        raise AccountError(f"Kies een pincode van minstens {MIN_PIN} tekens.")
    if again is not None and pin != again:
        raise AccountError("De twee pincodes zijn niet gelijk.")


def hash_pin(pin: str, salt: str | None = None) -> tuple[str, str]:
    """(hash, zout) als hexadecimale tekst."""
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", pin.encode(), bytes.fromhex(salt), ITERATIONS)
    return digest.hex(), salt


def verify_pin(pin: str, pin_hash: str, salt: str) -> bool:
    return hmac.compare_digest(hash_pin(pin, salt)[0], pin_hash)
