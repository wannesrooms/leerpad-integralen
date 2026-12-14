"""View (MVC), enkel voor de beheerder: wie heeft zich geregistreerd, en pincode vergeten."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from ui.teacher_controller import TeacherController


class TeachersView:
    def __init__(self, controller: TeacherController) -> None:
        self._controller = controller

    def render(self) -> None:
        records = self._controller.teacher_records()
        st.subheader(f"Geregistreerde leraren ({len(records)})")
        st.caption("Leraren registreren zichzelf met een naam en pincode, achter het algemene "
                   "wachtwoord. Pincodes worden niet bewaard, enkel een versleutelde vorm: jij "
                   "kan ze dus niet zien, wel een nieuwe instellen.")
        if not records:
            st.info("Nog niemand geregistreerd.")
            return
        st.dataframe(pd.DataFrame.from_records([
            {"Naam": r.name, "Sinds": r.created.strftime("%d/%m/%Y")} for r in records]),
            hide_index=True, width="stretch")

        st.markdown("**Pincode vergeten?**")
        names = {r.username: r.name for r in records}
        with st.form("reset-pin", clear_on_submit=True):
            who = st.selectbox("Leraar", list(names), format_func=names.get)
            pin = st.text_input("Nieuwe pincode (geef ze aan de leraar)", type="password")
            if st.form_submit_button("Pincode instellen"):
                self._controller.handle_reset_pin(who, pin)
                st.rerun()
