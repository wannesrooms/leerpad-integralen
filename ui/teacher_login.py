"""Wachtwoord voor het lerarenscherm (enkel als er een wachtwoord ingesteld is).

Het wachtwoord staat in de secrets, nooit in de code of op GitHub:
    [leraar]
    wachtwoord = "..."
Lokaal zonder secrets kun je er gewoon in. Online (met een databank) zonder
wachtwoord blijft het scherm dicht: anders kan elke leerling met de link erin.
"""

from __future__ import annotations

import hmac

import streamlit as st

from ui.app_setup import secret, storage

LOGGED_IN = "leraar_ingelogd"


def teacher_logged_in() -> bool:
    """True als de leraar het scherm mag zien; tekent anders het inlogformulier."""
    password = secret("leraar", "wachtwoord", env="LEERPAD_LERAAR_WACHTWOORD")
    if not password:
        if storage().is_online:
            st.error("Er is nog geen wachtwoord voor het lerarenscherm ingesteld. "
                     "Voeg in de secrets van de app [leraar] wachtwoord = \"...\" toe.")
            return False
        return True  # lokaal in PyCharm: geen wachtwoord nodig
    if st.session_state.get(LOGGED_IN):
        return True

    st.markdown("### 🔒 Lerarenscherm")
    with st.form("login"):
        given = st.text_input("Wachtwoord", type="password")
        if st.form_submit_button("Inloggen", type="primary"):
            # compare_digest: even snel bij elk fout teken (geen hints via de wachttijd)
            if hmac.compare_digest(given.encode(), str(password).encode()):
                st.session_state[LOGGED_IN] = True
                st.rerun()
            st.error("Fout wachtwoord.")
    st.caption("Ben je leerling? [Ga naar de quiz](/)")
    return False


def logout_button() -> None:
    if st.session_state.get(LOGGED_IN) and st.sidebar.button("Uitloggen"):
        st.session_state.pop(LOGGED_IN)
        st.rerun()
