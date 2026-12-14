"""Gedeelde opbouw van de app (app.py), lokaal én online.

Waar de gegevens staan, hangt af van de geheime instellingen (secrets):
- .streamlit/secrets.toml met [database] url = "postgresql://..."  -> online databank
- geen secrets (gewoon in PyCharm)                                   -> data/resultaten.sqlite

st.cache_resource bewaart het resultaat voor de hele server: de vragenbank
(~10 s inlezen) en de verbinding met de databank worden maar één keer gemaakt,
voor alle leerlingen en leraren samen.
"""

from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Any

import streamlit as st

from model.methods import MethodGuideBook
from service import AccountService, QuizService
from storage import StorageFactory, choose_factory

DATA = Path(__file__).resolve().parent.parent / "data"
TIMEZONE = "Europe/Brussels"


def use_local_time() -> None:
    """De servers van Streamlit staan op UTC; zo tonen 'Laatst actief' en co. Belgische tijd."""
    if hasattr(time, "tzset"):  # bestaat niet op Windows, maar daar klopt de klok al
        os.environ["TZ"] = TIMEZONE
        time.tzset()


def secret(section: str, key: str | None, env: str | None = None) -> Any:
    """Leest st.secrets[section][key]; None als er geen secrets zijn (lokaal) of de sleutel ontbreekt.

    key None: de hele sectie (bv. [leraren] met een account per leraar).

    env: een omgevingsvariabele die ook mag (handig voor scripts en tests).
    """
    if env and os.environ.get(env):
        return os.environ[env]
    try:
        return st.secrets[section] if key is None else st.secrets[section][key]
    except (KeyError, FileNotFoundError, AttributeError):
        return None
    except Exception:  # StreamlitSecretNotFoundError als er nergens een secrets.toml is
        return None


@st.cache_resource(show_spinner="Verbinden met de databank...")
def storage() -> StorageFactory:
    return choose_factory(secret("database", "url", env="LEERPAD_DATABASE_URL"), DATA)


@st.cache_resource(show_spinner="Vragenbank inlezen...")
def build_service() -> QuizService:
    factory = storage()
    return QuizService.from_data_folder(DATA, factory.attempts(), factory.quizzes(),
                                        factory.own_questions())


@st.cache_resource(show_spinner=False)
def build_accounts() -> AccountService:
    """Eén AccountService voor de hele server (zo telt het slot op foute pincodes voor iedereen)."""
    return AccountService(storage().teachers())


@st.cache_resource(show_spinner=False)
def build_method_guides() -> MethodGuideBook:
    """De uitleg en uitgewerkte voorbeelden voor de hulppagina (data/method_help.json)."""
    return MethodGuideBook.load(DATA / "method_help.json")
