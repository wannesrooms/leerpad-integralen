"""Leraren: wie is ingelogd en wat mag die.

Leraren registreren zichzelf (naam + pincode) achter het algemene lerarenwachtwoord;
de beheerder logt in met een eigen wachtwoord uit de secrets.
"""

from model.accounts.access import Access, AccessGate
from model.accounts.credentials import AccountError, check_name, check_pin, hash_pin, username_for, verify_pin
from model.accounts.repository import InMemoryTeacherRepository, TeacherRecord, TeacherRepository
from model.accounts.teacher import ADMIN_USERNAME, Teacher

__all__ = [
    "Teacher", "ADMIN_USERNAME", "Access", "AccessGate", "AccountError",
    "check_name", "check_pin", "hash_pin", "verify_pin", "username_for",
    "TeacherRecord", "TeacherRepository", "InMemoryTeacherRepository",
]
