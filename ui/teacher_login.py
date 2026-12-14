"""Inloggen op het lerarenscherm, in twee stappen.

1. Het ALGEMENE wachtwoord voor leraren (dat deel je met alle leraren, bv. op KlasCement).
   Het houdt leerlingen buiten. Met het BEHEERDERSwachtwoord ben je meteen beheerder.
2. Daarachter logt elke leraar in met een eigen naam en pincode. De eerste keer kiest
   een leraar die zelf ("registreren"). Zo weet de app van wie een vraag of quiz is.

De wachtwoorden staan in de secrets, nooit in de code of op GitHub:
    [leraar]
    wachtwoord = "..."      # algemeen, voor alle leraren
    [beheerder]
    wachtwoord = "..."      # enkel voor jou
Lokaal zonder secrets kun je er gewoon in, als beheerder. Online zonder algemeen
wachtwoord blijft het scherm dicht: anders kan elke leerling met de link erin.
"""

from __future__ import annotations

import streamlit as st

from model.accounts import Access, AccessGate, AccountError, Teacher
from ui.app_setup import build_accounts, secret, storage
from ui.manual import manual_button

GATE = "leraar_toegang"        # session_state: algemeen wachtwoord ingevuld
LOGGED_IN = "leraar_ingelogd"  # session_state: de ingelogde Teacher


def gate() -> AccessGate:
    return AccessGate(secret("leraar", "wachtwoord", env="LEERPAD_LERAAR_WACHTWOORD"),
                      secret("beheerder", "wachtwoord", env="LEERPAD_BEHEERDER_WACHTWOORD"))


def current_teacher() -> Teacher | None:
    """De ingelogde leraar; tekent anders het juiste inlogformulier (en geeft None)."""
    door = gate()
    if not door.is_configured:
        if storage().is_online:
            st.error("Er is nog geen wachtwoord voor het lerarenscherm ingesteld. Voeg in de "
                     "secrets van de app [leraar] wachtwoord = \"...\" toe (en [beheerder] "
                     "wachtwoord voor jezelf).")
            return None
        return Teacher.admin()  # lokaal in PyCharm: geen wachtwoord nodig
    if isinstance(teacher := st.session_state.get(LOGGED_IN), Teacher):
        return teacher
    if st.session_state.get(GATE):
        _name_and_pin()
    else:
        _shared_password(door)
    manual_button(key="handleiding-login")
    st.caption("Ben je leerling? [Ga naar de quiz](/)")
    return None


def _shared_password(door: AccessGate) -> None:
    st.markdown("### 🔒 Lerarenscherm")
    with st.form("login"):
        given = st.text_input("Wachtwoord voor leraren", type="password")
        if st.form_submit_button("Verder", type="primary"):
            access = door.check(given)
            if access is Access.ADMIN:
                st.session_state[LOGGED_IN] = Teacher.admin()
                st.rerun()
            if access is Access.TEACHER:
                st.session_state[GATE] = True
                st.rerun()
            st.error("Fout wachtwoord.")


def _name_and_pin() -> None:
    accounts = build_accounts()
    st.markdown("### 👋 Wie ben je?")
    st.caption("Met je naam en pincode vind je je eigen quizzen en vragen terug. Andere leraren "
               "kunnen ze niet wijzigen of verwijderen.")
    login, register = st.tabs(["Inloggen", "Eerste keer? Registreer je"])
    with login:
        with st.form("teacher-login"):
            name = st.text_input("Naam")
            pin = st.text_input("Pincode", type="password")
            if st.form_submit_button("Inloggen", type="primary"):
                try:
                    st.session_state[LOGGED_IN] = accounts.login(name, pin)
                    st.rerun()
                except AccountError as error:
                    st.error(str(error))
        st.caption("Pincode vergeten? Vraag de beheerder om een nieuwe.")
    with register:
        with st.form("teacher-register"):
            name = st.text_input("Naam (zien de andere leraren)", placeholder="bv. An Peeters")
            pin = st.text_input("Kies een pincode (minstens 4 tekens)", type="password")
            again = st.text_input("Pincode nog eens", type="password")
            if st.form_submit_button("Registreren", type="primary"):
                try:
                    st.session_state[LOGGED_IN] = accounts.register(name, pin, again)
                    st.rerun()
                except AccountError as error:
                    st.error(str(error))


def account_sidebar(teacher: Teacher) -> None:
    """Wie is er ingelogd, en de knop om uit te loggen."""
    role = "beheerder" if teacher.is_admin else "leraar"
    st.sidebar.caption(f"Ingelogd als **{teacher.name}** ({role})")
    manual_button(st.sidebar, key="handleiding-zijbalk")
    if st.session_state.get(LOGGED_IN) and st.sidebar.button("Uitloggen"):
        st.session_state.pop(LOGGED_IN)
        st.session_state.pop(GATE, None)
        st.rerun()
